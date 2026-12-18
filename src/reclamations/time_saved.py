"""Temps gagné par réclamation : estimation, jamais présentée comme une mesure.

Référence manuelle : mesures de data/temps_manuel.csv (colonnes cas;secondes) si le fichier
en contient, sinon l'hypothèse de evaluation/config.json (360 s, fourchette 240 à 540 s,
non mesurée). Temps avec le système : durée médiane de validation humaine mesurée ;
le traitement automatique se fait pendant que l'agent travaille sur d'autres dossiers.
"""

import csv
import json
from pathlib import Path
from statistics import median

from reclamations.config import DATA_DIR, PROJECT_ROOT

CONFIG = PROJECT_ROOT / "evaluation" / "config.json"
MANUAL_TIMES = DATA_DIR / "temps_manuel.csv"


def measured_times(path: Path = MANUAL_TIMES) -> list[float]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8-sig", newline="") as file:
        return [float(row["secondes"]) for row in csv.DictReader(file, delimiter=";")
                if (row.get("secondes") or "").strip()]


def manual_reference(times: list[float] | None = None, config: Path = CONFIG) -> dict:
    """Mesures réelles si disponibles (médiane, min-max), sinon l'hypothèse configurée."""
    times = measured_times() if times is None else times
    if times:
        return {"seconds": median(times), "low": min(times), "high": max(times),
                "measured": True, "n": len(times),
                "source": "data/temps_manuel.csv (mesures de l'équipe)"}
    hypothesis = json.loads(config.read_text("utf-8"))["manual_time"]
    return {"seconds": hypothesis["seconds"], "low": hypothesis["low"],
            "high": hypothesis["high"], "measured": False, "n": 0,
            "source": "hypothèse de evaluation/config.json, non mesurée"}


def estimate(review_median_s: float | None, reference: dict | None = None) -> dict | None:
    """Gain estimé = référence manuelle - médiane de validation (fourchette comprise)."""
    if review_median_s is None:
        return None
    ref = reference or manual_reference()

    def saved(manual: float) -> float:
        return round(manual - review_median_s)

    return {
        "label": "estimation",
        "manual_s": ref["seconds"], "manual_low_s": ref["low"], "manual_high_s": ref["high"],
        "manual_measured": ref["measured"], "manual_n": ref["n"], "manual_source": ref["source"],
        "review_median_s": round(review_median_s, 1),
        "saved_s": saved(ref["seconds"]), "saved_low_s": saved(ref["low"]),
        "saved_high_s": saved(ref["high"]),
        "saved_ratio": round(saved(ref["seconds"]) / ref["seconds"], 3),
    }
