"""Chargement des jeux évalués, avec prise en compte des corrections humaines du gold."""

import csv

from reclamations.config import DATA_DIR
from reclamations.schemas import Labels, SyntheticComplaint

FIELDS = ("theme", "urgency", "service", "sentiment")
GENERATED = DATA_DIR / "generated"


def load_split(name: str) -> list[SyntheticComplaint]:
    lines = (GENERATED / f"{name}.jsonl").read_text("utf-8").splitlines()
    return [SyntheticComplaint.model_validate_json(line) for line in lines]


def load_gold() -> tuple[list[SyntheticComplaint], dict]:
    """Renvoie le gold corrigé et le bilan de la relecture (relecteurs, commentaires par id)."""
    items = load_split("gold")
    with (GENERATED / "gold_a_valider.csv").open(encoding="utf-8-sig", newline="") as file:
        rows = {row["id"]: row for row in csv.DictReader(file, delimiter=";")}
    if set(rows) != {i.id for i in items}:
        raise ValueError("gold_a_valider.csv ne correspond plus à gold.jsonl")
    stats = {"reviewed": 0, "corrected_fields": 0, "reviewers": {}, "comments": {},
             "corrections": {}}
    for item in items:
        row = rows[item.id]
        corrections = {f: row[f"corr_{f}"].strip() for f in FIELDS if row[f"corr_{f}"].strip()}
        reviewer = row["relu_par"].strip()
        stats["reviewed"] += bool(reviewer)
        stats["reviewers"][reviewer] = stats["reviewers"].get(reviewer, 0) + 1
        if row["commentaire"].strip():
            stats["comments"][item.id] = row["commentaire"].strip()
        stats["corrected_fields"] += len(corrections)
        if corrections:
            stats["corrections"][item.id] = sorted(corrections)
        # La validation Pydantic signale toute valeur hors taxonomie.
        item.labels = Labels.model_validate({**item.labels.model_dump(), **corrections})
    return items, stats
