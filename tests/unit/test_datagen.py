"""Garanties du jeu synthétique : effectifs, absence de fuite, cohérence des étiquettes."""

from collections import Counter, defaultdict
from datetime import timedelta

import pytest

from reclamations.config import DATA_DIR
from reclamations.datagen.generator import MIN_GAP, SPIKES, ComplaintGenerator, load_yaml
from reclamations.schemas import Language, Sentiment, Split, Theme, Urgency


@pytest.fixture(scope="module")
def items():
    return ComplaintGenerator(seed=42).generate()


@pytest.fixture(scope="module")
def concepts():
    return load_yaml(DATA_DIR / "templates" / "concepts.yaml")


def test_sizes(items):
    assert len({i.id for i in items}) == 500
    assert Counter(i.split for i in items) == {"train": 300, "val": 80, "test": 120}
    languages = Counter(i.language for i in items)
    assert languages["fr"] == 250 and languages["ar"] == 125
    assert languages["darija_ar"] + languages["darija_latn"] == 125
    assert 0.08 <= sum(i.duplicate_of is not None for i in items) / 500 <= 0.12


def test_generation_is_deterministic(items):
    assert ComplaintGenerator(seed=42).generate() == items


def test_concepts_never_cross_splits(items):
    splits = defaultdict(set)
    for item in items:
        splits[item.concept].add(item.split)
    assert all(len(s) == 1 for s in splits.values())


def test_label_phrases_never_cross_splits():
    phrases = load_yaml(DATA_DIR / "templates" / "phrases.yaml")
    groups = [*phrases["urgency"]["general"].values(), *phrases["urgency"]["admin"].values(),
              *phrases["sentiment"].values()]
    owner = {}
    for group in groups:
        for split, by_language in group.items():
            assert set(by_language) == set(Language)
            for sentence in (s for sentences in by_language.values() for s in sentences):
                assert owner.setdefault(sentence, split) == split, sentence


def test_texts_never_cross_splits(items):
    splits = defaultdict(set)
    for item in items:
        splits[item.text].add(item.split)
    assert all(len(s) == 1 for s in splits.values())


def test_duplicates_are_consistent(items):
    by_id = {i.id: i for i in items}
    for item in items:
        if item.duplicate_of is None:
            continue
        source = by_id[item.duplicate_of]
        assert source.duplicate_of is None
        assert (item.split, item.concept, item.quartier) == (
            source.split, source.concept, source.quartier)
        assert timedelta(0) < item.created_at - source.created_at < timedelta(days=7)


def test_no_unlabelled_duplicate(items):
    groups = defaultdict(list)
    for item in items:
        if item.duplicate_of is None:
            groups[item.concept, item.commune, item.quartier].append(item.created_at)
    for dates in groups.values():
        dates.sort()
        assert all(b - a >= MIN_GAP for a, b in zip(dates, dates[1:], strict=False))


def test_gold_is_a_clean_subset_of_test(items):
    gold = [i for i in items if i.is_gold]
    assert len(gold) == 100
    assert all(i.split is Split.TEST and i.duplicate_of is None for i in gold)
    assert Counter(i.language for i in gold) == {
        "fr": 50, "ar": 25, "darija_ar": 13, "darija_latn": 12}
    # Effectif minimal par classe : en dessous, un F1 macro n'a plus guère de sens.
    for name, values, minimum in (("theme", Theme, 8), ("urgency", Urgency, 20),
                                  ("sentiment", Sentiment, 25)):
        counts = Counter(getattr(i.labels, name) for i in gold)
        assert all(counts[v] >= minimum for v in values), (name, counts)


def test_spikes_stand_out(items):
    for spike in SPIKES:
        injected = [i for i in items if i.spike_id == spike.id]
        assert len(injected) == 12
        days = Counter(
            i.created_at.date() for i in items
            if i.labels.theme is spike.theme and i.commune == spike.commune)
        peak_days = {i.created_at.date() for i in injected}
        assert len(peak_days) <= 2
        assert max(days[d] for d in peak_days) >= 4
        assert max((n for d, n in days.items() if d not in peak_days), default=0) <= 3


def test_service_is_not_determined_by_theme(concepts):
    services = defaultdict(set)
    for concept in concepts:
        services[concept["theme"]].add(concept["service"])
    assert sum(len(s) > 1 for s in services.values()) >= 5


def test_every_split_covers_every_theme(concepts):
    assert {(c["theme"], c["split"]) for c in concepts} == {
        (theme, split) for theme in Theme for split in Split}


def test_expected_articles_exist(concepts):
    text = "\n".join(p.read_text(encoding="utf-8")
                     for p in (DATA_DIR / "regulations").glob("*.md"))
    assert all(f"## {c['article']} :" in text for c in concepts)


def test_texts_are_fully_rendered_and_keep_pii(items):
    for item in items:
        assert "{" not in item.text and "}" not in item.text
        assert all(p.value in item.text for p in item.pii)


DANGEROUS = {"urb_batiment_ruine", "eau_egout_bouche", "nui_odeurs_atelier",
             "tra_passage_pieton", "tra_feu_panne"}
BENIGN = {"dec_depotoir_sauvage", "adm_file_attente", "ecl_branches"}


def test_urgency_matches_situation(items, concepts):
    allowed = {c["id"]: set(c["urgency_allowed"]) for c in concepts}
    assert all(allowed[c] == {"haute"} for c in DANGEROUS)
    assert all("haute" not in allowed[c] for c in BENIGN)
    assert all(i.labels.urgency in allowed[i.concept] for i in items)


def test_public_transport_goes_to_police_administrative(concepts):
    buses = [c for c in concepts if c["id"].startswith("tra_") and c["article"] in
             ("TRA-1", "TRA-4")]
    assert len(buses) == 3
    assert {c["service"] for c in buses} == {"police_administrative"}
