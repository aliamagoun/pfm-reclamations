"""Qualité des brouillons du Rédacteur : contrôles automatiques et juge LLM (llama3).

    uv run python -m evaluation.drafts            # utilise le cache s'il existe
    uv run python -m evaluation.drafts --refresh  # régénère brouillons et jugements

Échantillon : 30 cas du gold (10 fr, 10 ar, 5 darija_ar, 5 darija_latn), traités comme dans le
graphe (Trieur, Enquêteur, Rédacteur, contrôle qualité, une révision au plus). Rien n'est réglé
sur ces résultats. Deux passes (qwen2.5 puis llama3) pour ne pas alterner les modèles en VRAM.
Le juge est d'une autre famille que le rédacteur, ce qui limite l'auto-complaisance ; il reste
un modèle de 8 B, peu fiable en arabe : ses notes complètent la validation humaine,
sans la remplacer.
"""

import argparse
import json
import random
import sys
import time
import warnings
from collections import defaultdict

import numpy as np
from pydantic import BaseModel, Field

from evaluation.data import load_gold
from reclamations.agents.enqueteur import investigate
from reclamations.agents.redacteur import REPLY_LANGUAGE, write_draft
from reclamations.agents.superviseur import ARTICLE_CODE, quality_issues
from reclamations.agents.trieur import triage
from reclamations.config import PROJECT_ROOT, get_settings
from reclamations.db import connect
from reclamations.llm.client import LLMClient
from reclamations.schemas import Language

REPORTS = PROJECT_ROOT / "evaluation" / "reports"
CACHE = REPORTS / "drafts_judged.json"
SAMPLE = {"fr": 10, "ar": 10, "darija_ar": 5, "darija_latn": 5}
CRITERIA = ("pertinence", "exactitude", "langue_ton", "clarte")

JUDGE_PROMPT = """Tu évalues des projets de réponse rédigés par un assistant pour une commune \
marocaine, en réponse à des réclamations de citoyens. Sois exigeant et factuel.

Note chaque critère de 1 (très mauvais) à 5 (parfait) :
- pertinence : la réponse traite le problème réellement décrit (lieu, nature, durée).
- exactitude : les engagements et délais correspondent aux articles fournis ; aucun article \
inventé, aucune promesse absente des articles ; l'article cité s'applique à la situation.
- langue_ton : réponse dans la langue attendue, ton courtois et institutionnel.
- clarte : texte clair, bien structuré, sans répétition ni passage incompréhensible.
Puis « acceptable » : true seulement si un agent pourrait envoyer la réponse sans la modifier.

À savoir : [NOM], [TEL], [CIN], [EMAIL] sont des données masquées ; la formule de politesse \
générique (« Madame, Monsieur ») est voulue, le nom du citoyen n'étant pas conservé.
Justification : une ou deux phrases, en français."""


class Judgment(BaseModel):
    pertinence: int = Field(ge=1, le=5)
    exactitude: int = Field(ge=1, le=5)
    langue_ton: int = Field(ge=1, le=5)
    clarte: int = Field(ge=1, le=5)
    acceptable: bool
    justification: str


def sample_items():
    items, _ = load_gold()
    rng = random.Random(8)
    chosen = []
    for language, n in SAMPLE.items():
        pool = sorted((i for i in items if i.language.value == language), key=lambda i: i.id)
        chosen += rng.sample(pool, n)
    return chosen


def generate(items) -> dict:
    """Passe 1 (qwen2.5) : parcours du graphe sans la base d'état ni l'humain."""
    client = LLMClient()
    results = {}
    with connect() as conn:
        rows = {r["id"]: r for r in conn.execute(
            "SELECT id, text_masked, commune, embedding::text AS embedding FROM complaints "
            "WHERE id = ANY(%s)", ([i.id for i in items],))}
    for n, item in enumerate(items, 1):
        row = rows[item.id]
        language = item.language
        start = time.perf_counter()
        result = triage(row["text_masked"], language, np.array(json.loads(row["embedding"])),
                        client)
        inquiry = investigate(item.id, result.labels.theme.value)
        draft = write_draft(item.id, row["text_masked"], language, result.labels, inquiry,
                            row["commune"], client=client)
        issues = quality_issues(draft.model_dump(), inquiry.model_dump(), language.value)
        first_issues = issues
        if issues:  # même règle que le Superviseur : une révision au plus
            draft = write_draft(item.id, row["text_masked"], language, result.labels, inquiry,
                                row["commune"], issues, client=client)
            issues = quality_issues(draft.model_dump(), inquiry.model_dump(), language.value)
        cited = set(ARTICLE_CODE.findall(draft.body)) | {
            c for x in draft.citations for c in ARTICLE_CODE.findall(x)}
        results[item.id] = {
            "language": language.value, "text_masked": row["text_masked"],
            "labels": result.labels.model_dump(mode="json"),
            "articles": [a.model_dump() for a in inquiry.articles],
            "body": draft.body, "cited": sorted(cited),
            "expected_article": item.expected_article,
            "first_pass_issues": first_issues, "final_issues": issues,
            "seconds": round(time.perf_counter() - start, 1),
        }
        print(f"[{n}/{len(items)}] {item.id} {language.value} cite {sorted(cited)} "
              f"(attendu {item.expected_article}) défauts {issues}")
    return results


def judge(results: dict) -> None:
    """Passe 2 (llama3) : notation de chaque brouillon."""
    client = LLMClient(model=get_settings().judge_model)
    for n, (complaint_id, r) in enumerate(results.items(), 1):
        articles = "\n".join(f"- {a['article']} ({a['title']}) : {a['content']}"
                             for a in r["articles"])
        user = (f"Langue attendue de la réponse : {REPLY_LANGUAGE[Language(r['language'])]}\n\n"
                f"Réclamation (masquée) :\n{r['text_masked']}\n\n"
                f"Articles fournis à l'assistant :\n{articles}\n\n"
                f"Réponse à évaluer :\n{r['body']}")
        verdict = client.generate_structured(
            [{"role": "system", "content": JUDGE_PROMPT}, {"role": "user", "content": user}],
            Judgment)
        r["judgment"] = verdict.model_dump()
        r["judge_model"] = client.model
        print(f"[{n}/{len(results)}] {complaint_id} acceptable={verdict.acceptable} "
              f"{[getattr(verdict, c) for c in CRITERIA]}")


def sanity_check(results: dict) -> dict:
    """Le juge sait-il rejeter de mauvaises réponses ? Deux dégradations volontaires par cas :
    réponse d'un autre dossier (hors sujet) et article cité remplacé par un code inexistant."""
    client = LLMClient(model=get_settings().judge_model)
    cases = list(results.items())[:10]
    verdicts = {"hors_sujet": [], "article_invente": []}
    for n, (complaint_id, r) in enumerate(cases):
        other = next(o for _, o in cases[n + 1:] + cases[:n]
                     if o["labels"]["theme"] != r["labels"]["theme"])
        wrong = r["body"]
        for code in r["cited"] or []:
            wrong = wrong.replace(code, "ZZZ-9")
        for kind, body in (("hors_sujet", other["body"]), ("article_invente", wrong)):
            articles = "\n".join(f"- {a['article']} ({a['title']}) : {a['content']}"
                                 for a in r["articles"])
            user = (f"Langue attendue de la réponse : "
                    f"{REPLY_LANGUAGE[Language(r['language'])]}\n\n"
                    f"Réclamation (masquée) :\n{r['text_masked']}\n\n"
                    f"Articles fournis à l'assistant :\n{articles}\n\n"
                    f"Réponse à évaluer :\n{body}")
            verdict = client.generate_structured(
                [{"role": "system", "content": JUDGE_PROMPT}, {"role": "user", "content": user}],
                Judgment)
            verdicts[kind].append(verdict.acceptable)
        print(f"contrôle du juge {complaint_id} : hors sujet accepté={verdicts['hors_sujet'][-1]}, "
              f"article inventé accepté={verdicts['article_invente'][-1]}")
    return {kind: {"n": len(v), "wrongly_accepted": round(sum(v) / len(v), 3)}
            for kind, v in verdicts.items()}


def summarize(results: dict) -> dict:
    groups = defaultdict(list)
    for r in results.values():
        groups[r["language"]].append(r)
        groups["total"].append(r)

    def stats(rows: list[dict]) -> dict:
        n = len(rows)
        return {
            "n": n,
            "expected_article_cited": round(sum(r["expected_article"] in r["cited"]
                                                for r in rows) / n, 3),
            "conform_first_pass": round(sum(not r["first_pass_issues"] for r in rows) / n, 3),
            "conform_after_revision": round(sum(not r["final_issues"] for r in rows) / n, 3),
            "judge_acceptable": round(sum(r["judgment"]["acceptable"] for r in rows) / n, 3),
            **{f"judge_{c}": round(sum(r["judgment"][c] for r in rows) / n, 2)
               for c in CRITERIA},
            "seconds_mean": round(sum(r["seconds"] for r in rows) / n, 1),
        }

    return {group: stats(rows) for group, rows in groups.items()}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    warnings.filterwarnings("ignore")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="store_true")
    args = parser.parse_args()
    cached = json.loads(CACHE.read_text("utf-8")) if CACHE.exists() and not args.refresh else {}
    results = cached.get("cases") or generate(sample_items())
    if any("judgment" not in r for r in results.values()):
        judge(results)
    summary = summarize(results)
    judge_check = cached.get("judge_check") or sanity_check(results)
    REPORTS.mkdir(parents=True, exist_ok=True)
    CACHE.write_text(json.dumps({"summary": summary, "judge_check": judge_check,
                                 "cases": results}, indent=1,
                                ensure_ascii=False) + "\n", "utf-8")
    print(json.dumps({"total": summary["total"], "judge_check": judge_check}, indent=1))


if __name__ == "__main__":
    main()
