"""Évaluation du Trieur : LLM seul, classifieur seul, hybride.

1. Réglage des poids de fusion :  uv run python -m evaluation.classification --split val --tune
   Français et arabe : sur val. Darija : val + train, en excluant à chaque fois le concept évalué
   (des exemples few-shot comme du classifieur), car val ne contient que 20 cas en Darija.
2. Mesure finale sur le gold :    uv run python -m evaluation.classification --split gold

Le gold ne sert jamais au réglage. Les prédictions du LLM sont mises en cache : si vous corrigez
des étiquettes du gold, relancer la commande 2 recalcule les scores sans rappeler le LLM.
"""

import argparse
import json
import sys
import time
import warnings
from collections import Counter

import numpy as np
from sklearn.metrics import confusion_matrix, f1_score

from evaluation.data import FIELDS, load_gold, load_split
from reclamations.agents import trieur
from reclamations.agents.classifier import ComplaintClassifier, load_classifier
from reclamations.config import PROJECT_ROOT, get_settings
from reclamations.db import connect
from reclamations.llm.client import LLMClient
from reclamations.schemas import Labels, Language

REPORTS = PROJECT_ROOT / "evaluation" / "reports"
SYSTEMS = {"llm": "LLM seul", "classifier": "Classifieur seul", "hybrid": "Hybride"}
TARGET = 0.85
# Concepts dont la règle d'annotation est discutable, avec l'autre réponse défendable.
# Identifiés APRÈS lecture des erreurs du gold : jamais utilisés pour régler le système.
AMBIGUOUS = {
    ("tra_passage_pieton", "theme"): "voirie",
    ("urb_note_renseignement", "theme"): "administration",
    ("urb_note_renseignement", "service"): "etat_civil_accueil",
    ("nui_atelier_bruyant", "service"): "urbanisme",
}


def load_inputs(ids: list[str]) -> tuple[list[str], np.ndarray]:
    """Texte masqué et embedding tels que stockés en base, dans l'ordre demandé."""
    with connect() as conn:
        rows = {r["id"]: r for r in conn.execute(
            "SELECT id, text_masked, embedding::text AS v FROM complaints WHERE id = ANY(%s)",
            (ids,))}
    vectors = np.array([json.loads(rows[i]["v"]) for i in ids])
    return [rows[i]["text_masked"] for i in ids], vectors


def llm_predictions(split: str, items, texts: list[str], vectors: np.ndarray,
                    refresh: bool, excluded: list[list[str]] | None = None,
                    ) -> tuple[list[Labels], dict]:
    path = REPORTS / f"predictions_llm_{split}.json"
    ids = [i.id for i in items]
    excluded = excluded or [[] for _ in ids]
    if path.exists() and not refresh:
        cache = json.loads(path.read_text("utf-8"))
        if list(cache["predictions"]) == ids:
            return [Labels(**cache["predictions"][i]) for i in ids], cache["meta"]
    client = LLMClient()
    start = time.perf_counter()
    predictions = []
    for item, text, vector, skip in zip(items, texts, vectors, excluded, strict=True):
        examples = trieur.find_examples(vector, exclude_ids=skip, train_only=True)
        # Langue de référence : identique à la détection (evaluation.preprocessing : 100 %).
        predictions.append(trieur.classify_with_llm(text, item.language, examples, client))
    meta = {"model": client.model, "n_examples": trieur.N_EXAMPLES,
            "seconds_per_complaint": round((time.perf_counter() - start) / len(ids), 2)}
    path.write_text(json.dumps(
        {"meta": meta, "predictions": {i: p.model_dump(mode="json")
                                       for i, p in zip(ids, predictions, strict=True)}},
        indent=1), encoding="utf-8", newline="\n")
    return predictions, meta


def macro_f1(truth: list[str], predicted: list[str]) -> float:
    """Moyenne sur les classes présentes dans la vérité terrain."""
    return float(f1_score(truth, predicted, labels=sorted(set(truth)), average="macro",
                          zero_division=0))


def column(labels: list[Labels], field: str) -> list[str]:
    return [getattr(item, field).value for item in labels]


def fuse_all(llm, probabilities, weights) -> list[Labels]:
    return [trieur.fuse(a, p, weights)[0] for a, p in zip(llm, probabilities, strict=True)]


def fuse_by_group(items, llm, probabilities, weights) -> list[Labels]:
    return [trieur.fuse(a, p, weights[trieur.language_group(i.language)])[0]
            for i, a, p in zip(items, llm, probabilities, strict=True)]


def darija_held_out(refresh: bool):
    """Prédictions sur la Darija de train, chaque concept étant exclu quand il est évalué."""
    train = load_split("train")
    texts, vectors = load_inputs([i.id for i in train])
    index = [k for k, i in enumerate(train) if trieur.language_group(i.language) == "darija"]
    items = [train[k] for k in index]
    same_concept = {c: [i.id for i in train if i.concept == c] for c in {i.concept for i in train}}
    llm, _ = llm_predictions("train_darija", items, [texts[k] for k in index], vectors[index],
                             refresh, [same_concept[i.concept] for i in items])
    models = {}
    for concept in {i.concept for i in items}:
        keep = [k for k, i in enumerate(train) if i.concept != concept]
        models[concept] = ComplaintClassifier().fit(vectors[keep], [train[k].labels for k in keep])
    probabilities = [models[train[k].concept].predict_proba(vectors[[k]])[0] for k in index]
    return items, llm, probabilities


def tune_weights(truth, llm, probabilities) -> dict[str, float]:
    """Meilleur poids du LLM par champ ; à égalité, le plus proche de 0,5."""
    grid = [round(0.05 * i, 2) for i in range(21)]
    weights = {}
    for field in FIELDS:
        def score(w, field=field):
            fused = fuse_all(llm, probabilities, dict.fromkeys(FIELDS, w))
            f1 = macro_f1(column(truth, field), column(fused, field))
            return round(f1, 4), -abs(w - 0.5)
        weights[field] = max(grid, key=score)
    return weights


def compute_metrics(items, truth, outputs) -> dict:
    metrics = {}
    for system, predicted in outputs.items():
        metrics[system] = {}
        for field in FIELDS:
            t, p = column(truth, field), column(predicted, field)
            by_language = {}
            for language in Language:
                index = [k for k, item in enumerate(items) if item.language is language]
                by_language[language.value] = round(
                    macro_f1([t[k] for k in index], [p[k] for k in index]), 3)
            metrics[system][field] = {
                "f1": round(macro_f1(t, p), 3), "by_language": by_language,
                "gap": round(max(by_language.values()) - min(by_language.values()), 3)}
    return metrics


def bootstrap_interval(truth: list[str], predicted: list[str]) -> tuple[float, float]:
    """Intervalle à 95 % par rééchantillonnage : utile avec seulement 100 cas."""
    rng = np.random.default_rng(0)
    t, p = np.array(truth), np.array(predicted)
    scores = [macro_f1(list(t[k]), list(p[k]))
              for k in (rng.integers(0, len(t), len(t)) for _ in range(500))]
    return tuple(round(float(x), 2) for x in np.percentile(scores, [2.5, 97.5]))


def write_report(split, items, truth, outputs, metrics, weights, meta, review) -> None:
    counts = Counter(i.language.value for i in items)
    lines = [f"# Évaluation du Trieur : {split} ({len(items)} cas)", ""]
    if review:
        if review["reviewers"] == {"equipe + assistance LLM": len(items)}:
            lines += ["Relecture : gold vérifié avec l'assistance d'un LLM (2 corrections "
                      "d'urgence : R-0008, R-0204), puis contrôlé par l'équipe sur un "
                      "échantillon de 20 cas.", ""]
        lines += [f"Bilan : {review['reviewed']}/{len(items)} cas relus, "
                  f"{review['corrected_fields']} étiquettes corrigées, "
                  f"{len(review['comments'])} cas commentés."]
        if review["reviewed"] < len(items):
            lines += ["", "**Scores provisoires : la relecture du gold n'est pas terminée.**"]
        lines += [""]
    lines += [
        f"Modèle : `{meta['model']}`, {meta['n_examples']} exemples few-shot, "
        f"{meta['seconds_per_complaint']} s par réclamation (LLM).",
        *(f"Poids du LLM dans la fusion, {group} : "
          + ", ".join(f"{f} {w}" for f, w in by_field.items()) + "."
          for group, by_field in weights.items()), "",
        "## F1 macro par champ", "",
        "| Champ | " + " | ".join(SYSTEMS.values()) + f" | IC 95 % hybride | ≥ {TARGET} |",
        "|---|---|---|---|---|---|"]
    for field in FIELDS:
        low, high = bootstrap_interval(column(truth, field), column(outputs["hybrid"], field))
        hybrid = metrics["hybrid"][field]["f1"]
        lines.append(f"| {field} | " + " | ".join(f"{metrics[s][field]['f1']:.3f}" for s in SYSTEMS)
                     + f" | {low:.2f} à {high:.2f} | {'oui' if hybrid >= TARGET else 'non'} |")
    for system, title in SYSTEMS.items():
        lines += ["", f"## F1 macro par langue : {title}", "",
                  "| Champ | " + " | ".join(f"{x.value} (n={counts[x.value]})" for x in Language)
                  + " | Écart max |", "|---|---|---|---|---|---|"]
        for field in FIELDS:
            m = metrics[system][field]
            lines.append(f"| {field} | " + " | ".join(f"{v:.3f}" for v in m["by_language"].values())
                         + f" | {m['gap']:.3f} |")
    lines += ["", "Les effectifs par langue sont faibles : un seul cas déplace nettement le score."]
    lines += ["", "## Matrices de confusion (hybride)", "",
              "Lignes : vérité. Colonnes : prédiction."]
    for field in FIELDS:
        t, p = column(truth, field), column(outputs["hybrid"], field)
        values = sorted(set(t) | set(p))
        lines += ["", f"### {field}", "", "| | " + " | ".join(values) + " |",
                  "|---" * (len(values) + 1) + "|"]
        for value, row in zip(values, confusion_matrix(t, p, labels=values), strict=True):
            lines.append(f"| **{value}** | " + " | ".join(str(n) if n else "·" for n in row) + " |")
    lines += posthoc_section(items, truth, outputs["hybrid"], metrics)
    lines += ["", "## Erreurs de l'hybride par concept", "",
              "| Champ | Concept | Vérité → prédiction | Cas |", "|---|---|---|---|"]
    for field in FIELDS:
        errors = Counter(
            (item.concept, a, b) for item, a, b in
            zip(items, column(truth, field), column(outputs["hybrid"], field), strict=True)
            if a != b)
        lines += [f"| {field} | {c} | {a} → {b} | {n} |" for (c, a, b), n in errors.most_common()]
    if review:
        lines += commented_errors(items, truth, outputs["hybrid"], review)
    (REPORTS / f"classification_{split}.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def commented_errors(items, truth, hybrid, review: dict) -> list[str]:
    """Erreurs de l'hybride croisées avec les commentaires de la relecture du gold.

    Une erreur est « expliquée » si le modèle a choisi l'autre réponse défendable d'un concept
    ambigu, ou si elle porte sur une étiquette corrigée par la relecture.
    """
    comments, corrected = review["comments"], review["corrections"]
    rows, explained, total, correct = [], 0, 0, []
    for item, t, p in zip(items, truth, hybrid, strict=True):
        wrong = [f for f in FIELDS if getattr(t, f) != getattr(p, f)]
        total += len(wrong)
        if item.id not in comments:
            continue
        if not wrong:
            correct.append(item.id)
            continue
        cells = []
        for f in wrong:
            linked = (AMBIGUOUS.get((item.concept, f)) == getattr(p, f)
                      or f in corrected.get(item.id, []))
            explained += linked
            cells.append(f"{f} : {getattr(t, f)} → {getattr(p, f)}"
                         + ("" if linked else " *(sans lien)*"))
        rows.append(f"| {item.id} | {item.language.value} | {', '.join(cells)} "
                    f"| {comments[item.id]} |")
    return ["", "## Erreurs commentées par la relecture du gold", "",
            f"{explained} des {total} erreurs (champ × cas) sont expliquées par un commentaire "
            "de la relecture : autre réponse défendable d'un concept ambigu, ou étiquette "
            "corrigée. Les erreurs marquées *(sans lien)* touchent un cas commenté, mais un autre "
            "champ que celui du commentaire. Les commentaires ont été écrits sur le gold, pas sur "
            "les prédictions : ils aident à lire les erreurs, sans servir au réglage.", "",
            "| Cas | Langue | Erreurs (vérité → prédiction) | Commentaire de la relecture |",
            "|---|---|---|---|", *rows, "",
            f"Cas commentés mais correctement classés : {len(correct)} "
            f"({', '.join(correct) or 'aucun'})."]


def posthoc_section(items, truth, hybrid, metrics) -> list[str]:
    """F1 si l'on accepte aussi la réponse alternative des concepts ambigus."""
    lines = ["", "## Analyse a posteriori (non officielle)", "",
             "**Ces chiffres ne sont pas les scores officiels.** Calculés après lecture "
             "des erreurs du gold, ils n'ont servi à aucun réglage : prompt, guide et poids sont "
             "restés inchangés.", "",
             "Pour trois concepts, la règle d'annotation est discutable et le modèle choisit "
             "systématiquement l'autre réponse défendable :", "",
             "| Concept | Réponse du guide | Autre réponse défendable |", "|---|---|---|",
             "| Passage piéton devant une école | thème transport | thème voirie |",
             "| Note de renseignements urbanistiques | thème et service urbanisme "
             "| thème administration, service etat_civil_accueil |",
             "| Atelier bruyant | service police_administrative | service urbanisme |", "",
             "| Champ | F1 officiel (hybride) | F1 en acceptant les deux réponses |",
             "|---|---|---|"]
    for field in FIELDS:
        lenient = [
            t if AMBIGUOUS.get((item.concept, field)) == p else p
            for item, t, p in zip(items, column(truth, field), column(hybrid, field), strict=True)]
        lines.append(f"| {field} | {metrics['hybrid'][field]['f1']:.3f} "
                     f"| {macro_f1(column(truth, field), lenient):.3f} |")
    lines += ["", "**Pourquoi le classifieur seul est faible** : par construction du split, les "
              "situations du test (concepts) ne sont jamais vues à l'entraînement. Avec 300 "
              "exemples, la régression logistique sur embeddings reconnaît des situations proches "
              "de celles qu'elle a apprises, mais généralise mal à des situations nouvelles ; le "
              "LLM, lui, s'appuie sur les définitions du prompt."]
    return lines


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    warnings.filterwarnings("ignore", category=FutureWarning)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=["val", "gold"], required=True)
    parser.add_argument("--tune", action="store_true")
    parser.add_argument("--refresh", action="store_true", help="rappelle le LLM")
    args = parser.parse_args()
    if args.tune and args.split != "val":
        parser.error("le réglage n'est autorisé que sur val")

    items, review = load_gold() if args.split == "gold" else (load_split("val"), None)
    truth = [i.labels for i in items]
    ids = [i.id for i in items]
    texts, vectors = load_inputs(ids)
    REPORTS.mkdir(parents=True, exist_ok=True)
    llm, meta = llm_predictions(args.split, items, texts, vectors, args.refresh)
    if meta["model"] != get_settings().llm_model:
        print(f"Attention : cache issu de {meta['model']} (--refresh pour refaire)")
    probabilities = load_classifier().predict_proba(vectors)
    if args.tune:
        extra_items, extra_llm, extra_probabilities = darija_held_out(args.refresh)
        pool = [*zip(items, llm, probabilities, strict=True),
                *zip(extra_items, extra_llm, extra_probabilities, strict=True)]
        weights = {}
        for group in ("standard", "darija"):
            rows = [r for r in pool if trieur.language_group(r[0].language) == group]
            group_truth = [r[0].labels for r in rows]
            group_llm, group_probabilities = [r[1] for r in rows], [r[2] for r in rows]
            weights[group] = tune_weights(group_truth, group_llm, group_probabilities)
            fused = fuse_all(group_llm, group_probabilities, weights[group])
            print(f"Réglage {group} (n={len(rows)})", {
                f: (round(macro_f1(column(group_truth, f), column(group_llm, f)), 3),
                    round(macro_f1(column(group_truth, f), column(fused, f)), 3))
                for f in FIELDS}, "(LLM seul, hybride)")
        trieur.WEIGHTS_PATH.write_text(json.dumps(weights, indent=2) + "\n", encoding="utf-8")
        trieur.load_weights.cache_clear()
    weights = trieur.load_weights()
    classifier = [Labels(**{f: max(p[f], key=p[f].get) for f in FIELDS}) for p in probabilities]
    outputs = {"llm": llm, "classifier": classifier,
               "hybrid": fuse_by_group(items, llm, probabilities, weights)}
    metrics = compute_metrics(items, truth, outputs)
    write_report(args.split, items, truth, outputs, metrics, weights, meta, review)
    (REPORTS / f"classification_{args.split}.json").write_text(json.dumps(
        {"split": args.split, "n": len(items), "review": review, "weights": weights,
         "meta": meta, "metrics": metrics}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print((REPORTS / f"classification_{args.split}.md").read_text("utf-8"))


if __name__ == "__main__":
    main()
