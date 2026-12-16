"""Écrit docs/exemples_a_valider.md : 10 exemples par langue, à relire avant le chargement."""

import random

from reclamations.config import DATA_DIR, PROJECT_ROOT
from reclamations.schemas import Language, SyntheticComplaint

items = [
    SyntheticComplaint.model_validate_json(line)
    for split in ("train", "val", "test")
    for line in (DATA_DIR / "generated" / f"{split}.jsonl").read_text("utf-8").splitlines()
]
rng = random.Random(0)
lines = ["# Exemples à valider", "", "Données et identités fictives.", ""]
for language in Language:
    lines += [f"## {language.value}", ""]
    for item in rng.sample([i for i in items if i.language is language], 10):
        labels = item.labels
        lines += [
            f"**{item.id}** : {labels.theme} / {labels.urgency} / {labels.service} / "
            f"{labels.sentiment}",
            "",
            f"> {item.text}",
            "",
        ]
output = PROJECT_ROOT / "docs" / "exemples_a_valider.md"
output.write_text("\n".join(lines), encoding="utf-8", newline="\n")
print(output)
