"""Mesure langue, masquage et géocodage : uv run python -m evaluation.preprocessing"""

import sys
from collections import Counter

from evaluation.data import load_split
from reclamations.preprocessing.gazetteer import geocode
from reclamations.preprocessing.language import detect_language
from reclamations.preprocessing.pii import mask_pii


def measure(name: str, verbose: bool = False) -> dict:
    items = load_split(name)
    language_ok = place_ok = over_masked = clean = 0
    found, total = Counter(), Counter()
    for item in items:
        detected = detect_language(item.text)
        masked = mask_pii(item.text, detected)
        location = geocode(masked.text)
        language_ok += detected is item.language
        good_place = location is not None and (
            (location.commune, location.quartier) == (item.commune, item.quartier))
        place_ok += good_place
        for pii in item.pii:
            total[pii.type] += 1
            # Un nom masqué à moitié compte comme un échec.
            leaked = any(part in masked.text for part in pii.value.split()) \
                if pii.type == "name" else pii.value in masked.text
            found[pii.type] += not leaked
        if not item.pii:
            clean += 1
            over_masked += masked.text != item.text
        if verbose and (detected is not item.language or not good_place
                        or (not item.pii and masked.text != item.text)):
            print(item.id, item.language.value, detected.value, location, "\n ", masked.text)
    return {
        "split": name, "n": len(items),
        "language_accuracy": round(language_ok / len(items), 3),
        "geocoding_accuracy": round(place_ok / len(items), 3),
        "pii_recall": {k: f"{found[k]}/{total[k]}" for k in sorted(total)},
        "over_masked": f"{over_masked}/{clean}",
    }


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    for split in sys.argv[1:] or ("train", "val"):
        print(measure(split, verbose=True))
