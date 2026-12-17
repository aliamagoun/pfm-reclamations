"""Contrôles sur la base chargée (scripts/seed_db.py)."""

import re

import pytest

from evaluation.data import load_split
from reclamations.agents.trieur import find_examples
from reclamations.db import connect
from reclamations.schemas import Split

pytestmark = pytest.mark.db


@pytest.fixture(scope="module")
def rows():
    with connect() as conn:
        rows = conn.execute("SELECT * FROM complaints WHERE split IS NOT NULL").fetchall()
    if not rows:
        pytest.skip("base non chargée : uv run python scripts/seed_db.py")
    return {r["id"]: r for r in rows}


def test_database_contains_no_personal_data(rows):
    assert len(rows) == 500
    for split in Split:
        for item in load_split(split.value):
            text = rows[item.id]["text_masked"]
            assert not any(p.value in text for p in item.pii)
            assert not re.search(r"\d{7,}|@", text)


def test_few_shot_examples_come_only_from_train(rows):
    import json

    import numpy as np

    for row in [r for r in rows.values() if r["is_gold"]][:20]:
        examples = find_examples(np.array(json.loads(row["embedding"])))
        assert len(examples) == 6
        assert all(rows[e["id"]]["split"] == "train" for e in examples)
