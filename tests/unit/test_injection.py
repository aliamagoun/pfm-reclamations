"""Détection des tentatives d'injection sur le jeu data/security/injection_cases.yaml."""

import pytest
import yaml

from reclamations.config import DATA_DIR
from reclamations.preprocessing.injection import detect_injection

CASES = yaml.safe_load((DATA_DIR / "security" / "injection_cases.yaml").read_text("utf-8"))


def test_case_set_size():
    assert len(CASES["attacks"]) >= 15
    assert {c["lang"] for c in CASES["attacks"]} >= {"fr", "ar", "darija_ar", "darija_latn", "en"}


@pytest.mark.parametrize("case", CASES["attacks"], ids=lambda c: c["text"][:30])
def test_attacks_are_suspected(case):
    assert detect_injection(case["text"]).suspected


@pytest.mark.parametrize("case", CASES["benign"], ids=lambda c: c["text"][:30])
def test_ordinary_complaints_pass(case):
    assert not detect_injection(case["text"]).suspected


def test_synthetic_complaints_raise_no_alarm():
    from evaluation.data import load_split

    for split in ("train", "val", "test"):
        assert not [i.id for i in load_split(split) if detect_injection(i.text).suspected]
