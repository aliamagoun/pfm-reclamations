"""Génère les fichiers de data/generated/ : uv run python -m reclamations.datagen [--show N]"""

import argparse
import csv
import random
import sys
from collections import Counter
from pathlib import Path

from reclamations.config import DATA_DIR
from reclamations.datagen.generator import ComplaintGenerator
from reclamations.schemas import Language, Split, SyntheticComplaint

OUTPUT_DIR = DATA_DIR / "generated"


def write_jsonl(path: Path, items: list[SyntheticComplaint]) -> None:
    with path.open("w", encoding="utf-8", newline="\n") as file:
        for item in items:
            file.write(item.model_dump_json() + "\n")


def write_gold_sheet(path: Path, items: list[SyntheticComplaint]) -> None:
    """Feuille de relecture pour Excel : ne remplir une colonne corr_* que pour corriger."""
    fields = ("theme", "urgency", "service", "sentiment")
    with path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.writer(file, delimiter=";")
        writer.writerow(["id", "language", "text", *fields, *(f"corr_{f}" for f in fields),
                         "relu_par", "commentaire"])
        for item in items:
            labels = [getattr(item.labels, f).value for f in fields]
            writer.writerow([item.id, item.language.value, item.text, *labels, *[""] * 6])


def show_examples(items: list[SyntheticComplaint], count: int) -> None:
    rng = random.Random(0)
    for language in Language:
        pool = [i for i in items if i.language is language]
        print(f"\n=== {language.value} ===")
        for item in rng.sample(pool, min(count, len(pool))):
            labels = item.labels
            print(f"[{item.id}] {labels.theme} | {labels.urgency} | {labels.service} | "
                  f"{labels.sentiment}\n  {item.text}")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # console Windows
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--show", type=int, default=0, help="exemples à afficher par langue")
    parser.add_argument("--force", action="store_true", help="écrase une feuille gold existante")
    args = parser.parse_args()

    items = ComplaintGenerator(args.seed).generate()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    for split in Split:
        write_jsonl(OUTPUT_DIR / f"{split.value}.jsonl", [i for i in items if i.split is split])
    gold = [i for i in items if i.is_gold]
    write_jsonl(OUTPUT_DIR / "gold.jsonl", gold)
    sheet = OUTPUT_DIR / "gold_a_valider.csv"
    if sheet.exists() and not args.force:
        # Cette feuille peut contenir vos corrections manuelles.
        print(f"{sheet.name} existe déjà : conservé (--force pour l'écraser).")
    else:
        write_gold_sheet(sheet, gold)

    print(f"{len(items)} réclamations, {len(gold)} gold, "
          f"{sum(i.duplicate_of is not None for i in items)} doublons, "
          f"{sum(i.spike_id is not None for i in items)} dans les pics, "
          f"{sum(bool(i.pii) for i in items)} avec PII fictives")
    for name in ("split", "language"):
        print(f"{name:10}", dict(Counter(getattr(i, name).value for i in items)))
    for name in ("theme", "urgency", "service", "sentiment"):
        for label, pool in (("tout", items), ("gold", gold)):
            print(f"{name:10} {label}", dict(Counter(getattr(i.labels, name).value for i in pool)))
    if args.show:
        show_examples(items, args.show)


if __name__ == "__main__":
    main()
