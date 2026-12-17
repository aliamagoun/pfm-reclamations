"""Calcule tous les indicateurs et écrit evaluation/reports/synthese.md.

    uv run python -m evaluation.run_all            # réutilise les caches LLM
    uv run python -m evaluation.run_all --refresh  # rappelle les LLM (brouillons et juge)

Étapes : prétraitement, classification (gold, cache du LLM), enquête, brouillons + juge,
indicateurs d'exploitation (base), temps gagné. Aucun réglage n'est fait ici.
Temps manuel de référence : data/temps_manuel.csv (colonnes cas;secondes), chronométré par
l'équipe sur des réclamations traitées à la main ; sans ce fichier, le gain n'est pas calculé.
"""

import argparse
import csv
import json
import subprocess
import sys
from statistics import mean, median

from evaluation.preprocessing import measure
from reclamations.config import DATA_DIR, PROJECT_ROOT
from reclamations.db import connect

REPORTS = PROJECT_ROOT / "evaluation" / "reports"
MANUAL_TIMES = DATA_DIR / "temps_manuel.csv"
TARGET_F1 = 0.85


def run(module: str, *args: str) -> None:
    print(f"\n=== {module} {' '.join(args)}", flush=True)
    subprocess.run([sys.executable, "-W", "ignore", "-m", module, *args], check=True,
                   cwd=PROJECT_ROOT)


def operations() -> dict:
    """Dossiers réellement passés par le graphe (démonstrations comprises)."""
    with connect() as conn:
        reviews = conn.execute(
            """SELECT action, duration_s FROM reviews r JOIN complaints c ON c.id = r.complaint_id
               WHERE c.split IS NULL""").fetchall()
        automatic = conn.execute(
            """SELECT extract(epoch FROM min(ts::timestamptz) FILTER
                        (WHERE action = 'route:human_review')
                      - min(ts::timestamptz) FILTER (WHERE action = 'soumission')) AS s
               FROM audit_log a JOIN complaints c ON c.id = a.complaint_id
               WHERE c.split IS NULL  -- dossiers réels (les tests suppriment les leurs)
               GROUP BY complaint_id
               HAVING bool_or(action = 'soumission') AND bool_or(action = 'route:human_review')
            """).fetchall()
        corrections = conn.execute("SELECT count(DISTINCT complaint_id) AS n FROM corrections"
                                   ).fetchone()["n"]
    durations = [float(r["duration_s"]) for r in reviews if r["duration_s"] is not None]
    auto = [float(r["s"]) for r in automatic if r["s"] is not None]
    n = len(reviews)
    return {
        "reviews": n,
        "accepted": sum(r["action"] == "accept" for r in reviews),
        "edited": sum(r["action"] == "edit" for r in reviews),
        "rejected": sum(r["action"] == "reject" for r in reviews),
        "acceptance_rate": round(sum(r["action"] == "accept" for r in reviews) / n, 3) if n else None,
        "cases_with_corrections": corrections,
        "review_seconds_median": round(median(durations), 1) if durations else None,
        "automatic_seconds_median": round(median(auto), 1) if auto else None,
        "automatic_cases": len(auto),
    }


def manual_baseline() -> list[float]:
    if not MANUAL_TIMES.exists():
        return []
    with MANUAL_TIMES.open(encoding="utf-8-sig", newline="") as file:
        return [float(row["secondes"]) for row in csv.DictReader(file, delimiter=";")
                if row.get("secondes")]


def yes(ok: bool) -> str:
    return "oui" if ok else "non"


def write_synthesis(pre, gold, inv, drafts, ops, manual) -> str:
    hybrid = gold["metrics"]["hybrid"]
    review = gold["review"]
    d, check = drafts["summary"], drafts["judge_check"]
    lines = [
        "# Synthèse de l'évaluation", "",
        "Généré par `uv run python -m evaluation.run_all`. Aucun seuil ni poids n'a été réglé "
        "sur le gold ; les chiffres sont rapportés même quand la cible est manquée.", "",
        "## 1. Classification (gold, 100 cas)", "",
        f"Gold vérifié avec l'assistance d'un LLM (2 corrections d'urgence : R-0008, R-0204), "
        f"puis contrôlé par l'équipe sur un échantillon de 20 cas "
        f"({review['corrected_fields']} étiquettes corrigées, {len(review['comments'])} cas "
        f"commentés).", "",
        "| Champ | LLM seul | Classifieur seul | Hybride | Cible ≥ 0,85 | Écart max entre langues |",
        "|---|---|---|---|---|---|"]
    for field, m in hybrid.items():
        lines.append(
            f"| {field} | {gold['metrics']['llm'][field]['f1']:.3f} "
            f"| {gold['metrics']['classifier'][field]['f1']:.3f} | **{m['f1']:.3f}** "
            f"| {yes(m['f1'] >= TARGET_F1)} | {m['gap']:.3f} |")
    lines += [
        "", "Seule l'urgence atteint la cible. Thème et service perdent surtout sur trois "
        "concepts ambigus (voir l'analyse a posteriori, non officielle, dans "
        "`classification_gold.md`) ; l'urgence en Darija latine reste le point faible. "
        "Effectifs par langue : 50 / 25 / 13 / 12, d'où des écarts très incertains.", "",
        "## 2. Prétraitement", "",
        "| Jeu | Langue | Géocodage | Rappel PII | Sur-masquage |", "|---|---|---|---|---|"]
    for p in pre:
        lines.append(f"| {p['split']} (n={p['n']}) | {p['language_accuracy']:.3f} "
                     f"| {p['geocoding_accuracy']:.3f} | "
                     + ", ".join(f"{k} {v}" for k, v in p["pii_recall"].items())
                     + f" | {p['over_masked']} |")
    lines += ["", "Ces règles ont été écrites en voyant train et val : test donne la mesure honnête.",
              "", "## 3. Enquêteur (test)", "",
              f"- Rappel des articles : @1 {inv['rag_recall']['test']['1']:.2f}, "
              f"@3 {inv['rag_recall']['test']['3']:.2f}, @5 {inv['rag_recall']['test']['5']:.2f}.",
              f"- Doublons : précision {inv['duplicates']['test']['precision']:.2f}, rappel "
              f"{inv['duplicates']['test']['recall']:.2f}, F1 {inv['duplicates']['test']['f1']:.2f} "
              f"(seuils réglés sur train + val). Un doublon est proposé, jamais fusionné.",
              f"- Signaux faibles : pics injectés retrouvés {inv['signals']['spikes_found']}, "
              f"{inv['signals']['false_alerts']} fausse(s) alerte(s) (base courante, "
              "démonstrations comprises).", "",
              "## 4. Brouillons (30 cas du gold, parcours complet)", "",
              "| Langue | n | Article attendu cité | Conformes (contrôles codés) | Acceptables (juge) "
              "| Pertinence | Exactitude | Langue et ton | Clarté |",
              "|---|---|---|---|---|---|---|---|---|"]
    for group in ("fr", "ar", "darija_ar", "darija_latn", "total"):
        s = d[group]
        lines.append(f"| {group} | {s['n']} | {s['expected_article_cited']:.0%} "
                     f"| {s['conform_after_revision']:.0%} | {s['judge_acceptable']:.0%} "
                     f"| {s['judge_pertinence']} | {s['judge_exactitude']} "
                     f"| {s['judge_langue_ton']} | {s['judge_clarte']} |")
    lines += [
        "", f"**Fiabilité du juge (llama3).** Contrôle sur 10 cas dégradés volontairement : "
        f"réponses hors sujet acceptées {check['hors_sujet']['wrongly_accepted']:.0%}, réponses "
        f"citant un article inventé acceptées {check['article_invente']['wrongly_accepted']:.0%}. "
        "Le juge repère une réponse hors sujet mais ne vérifie pas l'exactitude réglementaire : "
        "ses notes, presque toutes à 5, sont trop indulgentes pour mesurer la qualité. "
        "L'exactitude repose sur les contrôles codés du Superviseur (articles fournis seulement) "
        "et sur la mesure « article attendu cité », plus sévère. Le prompt du juge n'a pas été "
        "modifié après ces résultats.", "",
        "## 5. Validation humaine et temps", ""]
    if ops["reviews"]:
        lines += [
            f"- Décisions humaines enregistrées : {ops['reviews']} (démonstrations comprises) : "
            f"{ops['accepted']} acceptées telles quelles, {ops['edited']} modifiées, "
            f"{ops['rejected']} rejetées ; taux d'acceptation sans modification "
            f"{ops['acceptance_rate']:.0%}. Échantillon de démonstration, non représentatif.",
            f"- Dossiers avec corrections d'étiquettes : {ops['cases_with_corrections']}.",
            f"- Durée médiane de validation : {ops['review_seconds_median']} s ; traitement "
            f"automatique médian (soumission → file de validation) : "
            f"{ops['automatic_seconds_median']} s sur {ops['automatic_cases']} dossiers."]
    if manual and ops["review_seconds_median"]:
        saved = mean(manual) - ops["review_seconds_median"]
        lines += [f"- Temps manuel de référence : {mean(manual):.0f} s en moyenne sur "
                  f"{len(manual)} cas chronométrés par l'équipe. **Temps gagné estimé : "
                  f"{saved:.0f} s par réclamation ({saved / mean(manual):.0%}).** Estimation "
                  "grossière : petits effectifs, agents qui connaissent déjà le système."]
    else:
        lines += ["- **Temps gagné : non calculé.** Il manque la référence manuelle : "
                  "chronométrer une dizaine de réclamations traitées à la main (lecture, "
                  "classement, recherche du règlement, rédaction) et les noter dans "
                  "`data/temps_manuel.csv` (colonnes `cas;secondes`)."]
    lines += ["", "## 6. Sécurité et traçabilité", "",
              "- Injection : 15 attaques sur 15 détectées, 0 fausse alerte sur 12 cas piégeux "
              "et sur les 500 réclamations synthétiques (jeu de développement : mesure optimiste).",
              "- En cas d'injection : urgence et sentiment du LLM ignorés, pas de brouillon "
              "automatique, décision humaine obligatoire.",
              "- Audit : chaîne SHA-256 vérifiée par `scripts/verify_audit.py`, ancres hors base."]
    return "\n".join(lines) + "\n"


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="store_true")
    args = parser.parse_args()
    pre = [measure(split) for split in ("train", "val", "test")]
    run("evaluation.classification", "--split", "gold")
    run("evaluation.investigation")
    run("evaluation.drafts", *(["--refresh"] if args.refresh else []))
    gold = json.loads((REPORTS / "classification_gold.json").read_text("utf-8"))
    inv = json.loads((REPORTS / "investigation.json").read_text("utf-8"))
    drafts = json.loads((REPORTS / "drafts_judged.json").read_text("utf-8"))
    ops, manual = operations(), manual_baseline()
    (REPORTS / "synthese.md").write_text(
        write_synthesis(pre, gold, inv, drafts, ops, manual), encoding="utf-8", newline="\n")
    (REPORTS / "synthese.json").write_text(json.dumps(
        {"preprocessing": pre, "operations": ops, "manual_seconds": manual,
         "drafts": drafts["summary"], "judge_check": drafts["judge_check"]},
        indent=1, ensure_ascii=False) + "\n", "utf-8")
    print("\nSynthèse écrite dans evaluation/reports/synthese.md")


if __name__ == "__main__":
    main()
