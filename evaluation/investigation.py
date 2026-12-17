"""Mesure de l'Enquêteur : rappel du RAG, doublons, signaux faibles.

Le thème utilisé ici est le thème de référence : les scores supposent un Trieur parfait.

Réglage des seuils de doublon, sur train + val uniquement :
    uv run python -m evaluation.investigation --tune
Mesure (rapport sur val et test) :
    uv run python -m evaluation.investigation
"""

import argparse
import itertools
import json
import sys
from datetime import timedelta

from evaluation.data import load_split
from reclamations.agents import enqueteur
from reclamations.config import PROJECT_ROOT
from reclamations.datagen.generator import SPIKES
from reclamations.db import connect

REPORTS = PROJECT_ROOT / "evaluation" / "reports"


def rag_recall(conn, items, ks=(1, 3, 5)) -> dict[int, float]:
    hits = dict.fromkeys(ks, 0)
    for item in items:
        found = [a.article for a in enqueteur.search_regulations(
            conn, item.id, item.labels.theme.value, max(ks))]
        for k in ks:
            hits[k] += item.expected_article in found[:k]
    return {k: round(hits[k] / len(items), 3) for k in ks}


def duplicate_scores(items, candidates, limits) -> dict:
    """Un doublon est juste s'il pointe vers l'incident d'origine ou l'un de ses doublons."""
    incident = {i.id: i.duplicate_of or i.id for i in items}
    tp = fp = fn = 0
    for item in items:
        predicted = enqueteur.pick_duplicate(candidates[item.id], limits, item.labels.theme.value)
        if predicted and item.duplicate_of and incident.get(predicted.id) == incident[item.id]:
            tp += 1
        elif predicted:
            fp += 1
            fn += item.duplicate_of is not None
        elif item.duplicate_of:
            fn += 1
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"precision": round(precision, 3), "recall": round(recall, 3), "f1": round(f1, 3),
            "true_positives": tp, "false_positives": fp, "missed": fn}


def tune(items, candidates) -> dict:
    grid = itertools.product([round(0.60 + 0.01 * i, 2) for i in range(38)],
                             [150, 300, 500], [72, 168])
    # À score égal, on préfère les seuils les plus stricts (moins de fusions abusives).
    return max(
        ({"similarity": s, "distance_m": d, "delta_h": h} for s, d, h in grid),
        key=lambda lim: (duplicate_scores(items, candidates, lim)["f1"],
                         lim["similarity"], -lim["distance_m"], -lim["delta_h"]))


def signal_scores(conn) -> dict:
    rows = conn.execute("SELECT commune, theme, day FROM signals ORDER BY day").fetchall()
    # Jours d'alerte consécutifs d'une même commune et d'un même thème : un seul signal.
    groups = []
    for row in rows:
        last = groups[-1] if groups else None
        if last and (last["commune"], last["theme"]) == (row["commune"], row["theme"]) \
                and row["day"] - last["end"] <= timedelta(days=1):
            last["end"] = row["day"]
        else:
            groups.append({"commune": row["commune"], "theme": row["theme"],
                           "start": row["day"], "end": row["day"]})
    found = []
    for spike in SPIKES:
        start = spike.start.date()
        found.append(any(
            g["commune"] == spike.commune and g["theme"] == spike.theme.value
            and start <= g["end"] and g["start"] <= start + timedelta(days=3) for g in groups))
    return {"spikes_found": f"{sum(found)}/{len(SPIKES)}",
            "false_alerts": len(groups) - sum(found),
            "alerts": [{**g, "start": g["start"].isoformat(), "end": g["end"].isoformat()}
                       for g in groups]}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tune", action="store_true")
    args = parser.parse_args()
    splits = {name: load_split(name) for name in ("train", "val", "test")}
    with connect() as conn:
        candidates = {i.id: enqueteur.find_similar(conn, i.id)
                      for items in splits.values() for i in items}
        if args.tune:
            limits = tune(splits["train"] + splits["val"], candidates)
            enqueteur.THRESHOLDS_PATH.write_text(json.dumps(limits, indent=2) + "\n", "utf-8")
        limits = enqueteur.thresholds()
        result = {
            "duplicate_thresholds": limits,
            "rag_recall": {s: rag_recall(conn, splits[s]) for s in ("val", "test")},
            "duplicates": {s: duplicate_scores(splits[s], candidates, limits)
                           for s in ("train", "val", "test")},
            "signals": signal_scores(conn),
        }
    REPORTS.mkdir(parents=True, exist_ok=True)
    (REPORTS / "investigation.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n", "utf-8")
    print(json.dumps({k: v for k, v in result.items() if k != "signals"}, indent=1))
    print({k: v for k, v in result["signals"].items() if k != "alerts"})
    for alert in result["signals"]["alerts"]:
        print("  alerte", alert)


if __name__ == "__main__":
    main()
