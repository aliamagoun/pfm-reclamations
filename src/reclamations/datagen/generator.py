"""Générateur déterministe de réclamations synthétiques.

Principes :
- les étiquettes sont tirées AVANT le texte, qui est construit pour les refléter ;
- un concept (toutes langues confondues) et une phrase d'urgence ou de sentiment
  n'appartiennent qu'à un seul split, afin d'éviter toute fuite vers le test ;
- un doublon reste dans le split de sa réclamation d'origine.
"""

import csv
import random
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path

import yaml

from reclamations.config import DATA_DIR
from reclamations.datagen.noise import add_noise
from reclamations.schemas import (
    Labels,
    Language,
    PiiItem,
    Sentiment,
    Split,
    SyntheticComplaint,
    Theme,
)

# Nombre de réclamations par split et par langue (total : 500).
QUOTAS: dict[Split, dict[Language, int]] = {
    Split.TRAIN: dict(zip(Language, (150, 75, 38, 37), strict=True)),
    Split.VAL: dict(zip(Language, (40, 20, 10, 10), strict=True)),
    Split.TEST: dict(zip(Language, (60, 30, 15, 15), strict=True)),
}
DUPLICATE_RATE = 0.10
GOLD_QUOTAS = dict(zip(Language, (50, 25, 13, 12), strict=True))

START = datetime(2026, 9, 1, tzinfo=UTC)
PERIOD_DAYS = 90
# Deux originaux de même concept et même quartier sont séparés d'au moins ce délai :
# sinon ils seraient de vrais doublons non étiquetés.
MIN_GAP = timedelta(days=21)
JITTER_DEG = 0.0008  # environ 90 m
PII_RATE = 0.35
# « haute » est favorisée car seule une partie des concepts l'autorise.
URGENCY_WEIGHTS = {"faible": 0.35, "moyenne": 0.25, "haute": 0.40}
CHANNELS = (("formulaire", "email", "reseaux_sociaux"), (0.5, 0.25, 0.25))


@dataclass(frozen=True)
class Spike:
    """Pic injecté : plaintes d'un même thème, dans une même commune, sur deux jours."""

    id: str
    theme: Theme
    commune: str
    start: datetime
    per_split: dict[Split, int]


_SPIKE_SPLITS = {Split.TRAIN: 7, Split.VAL: 2, Split.TEST: 3}
SPIKES = (
    Spike("pic_eau", Theme.EAU, "Béni Mellal", datetime(2026, 10, 12, tzinfo=UTC), _SPIKE_SPLITS),
    Spike("pic_dechets", Theme.DECHETS, "Khouribga", datetime(2026, 11, 9, tzinfo=UTC),
          _SPIKE_SPLITS),
)


@dataclass
class _Case:
    """Réclamation en construction, avant attribution de l'identifiant."""

    split: Split
    language: Language
    concept: dict
    place: dict
    urgency: str
    sentiment: str
    created_at: datetime
    spike_id: str | None = None
    source: "_Case | None" = None
    fields: dict = field(default_factory=dict)


def load_yaml(path: Path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def load_gazetteer(path: Path = DATA_DIR / "gazetteer.csv") -> list[dict]:
    with path.open(encoding="utf-8", newline="") as file:
        return [{**row, "lat": float(row["lat"]), "lon": float(row["lon"])}
                for row in csv.DictReader(file)]


class ComplaintGenerator:
    def __init__(self, seed: int = 42) -> None:
        self.rng = random.Random(seed)
        self.concepts = load_yaml(DATA_DIR / "templates" / "concepts.yaml")
        self.phrases = load_yaml(DATA_DIR / "templates" / "phrases.yaml")
        self.places = load_gazetteer()
        self._sentiment_decks: dict[Split, list[Sentiment]] = defaultdict(list)
        self._originals: dict[tuple[str, str, str], list[datetime]] = defaultdict(list)

    # ---------- Orchestration ----------

    def generate(self) -> list[SyntheticComplaint]:
        cases: list[_Case] = []
        for split, per_language in QUOTAS.items():
            cases.extend(self._generate_split(split, per_language))
        # Numérotation chronologique : l'identifiant ne révèle ni le split ni les étiquettes.
        cases.sort(key=lambda case: case.created_at)
        ids = {id(case): f"R-{index:04d}" for index, case in enumerate(cases, start=1)}
        complaints = [self._render(case, ids) for case in cases]
        self._select_gold(complaints)
        return complaints

    def _generate_split(self, split: Split, per_language: dict[Language, int]) -> list[_Case]:
        original_slots: list[Language] = []
        duplicate_slots: list[Language] = []
        for language, count in per_language.items():
            n_duplicates = round(count * DUPLICATE_RATE + 1e-9)
            duplicate_slots += [language] * n_duplicates
            original_slots += [language] * (count - n_duplicates)
        self.rng.shuffle(original_slots)

        cases: list[_Case] = []
        # Les pics sont placés en premier pour garantir leur effectif.
        for spike in SPIKES:
            for _ in range(spike.per_split[split]):
                cases.append(self._new_original(split, original_slots.pop(), spike.theme, spike))

        # Thèmes équilibrés au sein de chaque langue.
        by_language: dict[Language, int] = defaultdict(int)
        for language in original_slots:
            by_language[language] += 1
        for language, count in by_language.items():
            themes = self._balanced_themes(count)
            cases.extend(self._new_original(split, language, theme) for theme in themes)

        candidates = [case for case in cases if case.spike_id is None]
        sources = self.rng.sample(candidates, len(duplicate_slots))
        cases.extend(
            self._new_duplicate(source, language)
            for source, language in zip(sources, duplicate_slots, strict=True)
        )
        return cases

    def _balanced_themes(self, count: int) -> list[Theme]:
        themes: list[Theme] = []
        while len(themes) < count:
            block = list(Theme)
            self.rng.shuffle(block)
            themes += block
        return themes[:count]

    def _next_sentiment(self, split: Split) -> Sentiment:
        """Tire les sentiments par paquets mélangés, pour rester équilibré dans chaque split."""
        deck = self._sentiment_decks[split]
        if not deck:
            deck.extend(Sentiment)
            self.rng.shuffle(deck)
        return deck.pop()

    # ---------- Tirage des cas ----------

    def _new_original(
        self, split: Split, language: Language, theme: Theme, spike: Spike | None = None
    ) -> _Case:
        concepts = [c for c in self.concepts if c["theme"] == theme and c["split"] == split]
        places = [p for p in self.places if spike is None or p["commune"] == spike.commune]
        for _ in range(2000):
            concept = self.rng.choice(concepts)
            place = self.rng.choice(places)
            if spike:
                created_at = spike.start + timedelta(minutes=self.rng.randrange(8 * 60, 46 * 60))
            else:
                created_at = START + timedelta(minutes=self.rng.randrange(PERIOD_DAYS * 24 * 60))
            key = (concept["id"], place["commune"], place["quartier"])
            if all(abs(created_at - other) >= MIN_GAP for other in self._originals[key]):
                self._originals[key].append(created_at)
                break
        else:
            raise RuntimeError(f"Aucun emplacement libre pour {theme} / {split}")

        levels = concept["urgency_allowed"]
        urgency = self.rng.choices(levels, [URGENCY_WEIGHTS[level] for level in levels])[0]
        return _Case(
            split=split,
            language=language,
            concept=concept,
            place=place,
            urgency=urgency,
            sentiment=self._next_sentiment(split),
            created_at=created_at,
            spike_id=spike.id if spike else None,
        )

    def _new_duplicate(self, source: _Case, language: Language) -> _Case:
        """Même incident signalé par une autre personne, parfois dans une autre langue."""
        return _Case(
            split=source.split,
            language=language,
            concept=source.concept,
            place=source.place,
            urgency=source.urgency,
            sentiment=self._next_sentiment(source.split),
            created_at=source.created_at + timedelta(minutes=self.rng.randrange(60, 6 * 24 * 60)),
            source=source,
        )

    # ---------- Texte ----------

    def _render(self, case: _Case, ids: dict[int, str]) -> SyntheticComplaint:
        language = case.language.value
        variants = case.concept[language]
        problem = self.rng.choice(variants) if isinstance(variants, list) else variants
        kind = case.concept["kind"]
        urgency = self.rng.choice(
            self.phrases["urgency"][kind][case.urgency][case.split][language]
        )
        sentiment = self.rng.choice(
            self.phrases["sentiment"][case.sentiment][case.split][language]
        )
        parts = [problem, urgency, sentiment]
        if self.rng.random() < 0.15:
            parts = [sentiment, problem, urgency]
        if self.rng.random() < 0.5:
            parts.insert(0, self.rng.choice(self.phrases["greeting"][language]))
        # Le bruit est appliqué avant l'insertion du lieu et des PII, qui restent exacts.
        text = add_noise(" ".join(parts), case.language, self.rng)
        text = text.replace("{lieu}", self._place_text(case.place, case.language))
        pii_text, pii = self._pii(language)
        if pii_text:
            text = f"{text} {pii_text}"

        jitter = (self.rng.uniform(-JITTER_DEG, JITTER_DEG) for _ in range(2))
        return SyntheticComplaint(
            id=ids[id(case)],
            channel=self.rng.choices(*CHANNELS)[0],
            language=case.language,
            text=text,
            labels=Labels(
                theme=case.concept["theme"],
                urgency=case.urgency,
                service=case.concept["service"],
                sentiment=case.sentiment,
            ),
            commune=case.place["commune"],
            quartier=case.place["quartier"],
            lat=round(case.place["lat"] + next(jitter), 6),
            lon=round(case.place["lon"] + next(jitter), 6),
            created_at=case.created_at,
            split=case.split,
            concept=case.concept["id"],
            expected_article=case.concept["article"],
            duplicate_of=ids[id(case.source)] if case.source else None,
            spike_id=case.spike_id,
            pii=pii,
        )

    def _place_text(self, place: dict, language: Language) -> str:
        if language is Language.FR:
            return self.rng.choice((
                f"au quartier {place['quartier']} à {place['commune']}",
                f"à {place['commune']}, quartier {place['quartier']}",
            ))
        if language is Language.DARIJA_LATN:
            return f"f {place['quartier']}, {place['commune']}".replace("é", "e").lower()
        prefix, joiner = ("ب", "في ") if language is Language.AR else ("ف", "ف")
        # « ب + ال » et « ف + ال » restent attachés, comme dans l'usage courant.
        return f"{prefix}{place['quartier_ar']} {joiner}{place['commune_ar']}"

    def _pii(self, language: str) -> tuple[str, list[PiiItem]]:
        if self.rng.random() >= PII_RATE:
            return "", []
        template = self.rng.choice(self.phrases["pii"][language])
        alphabet = "arab" if language in ("ar", "darija_ar") else "latn"
        digits = f"{self.rng.randrange(10_000):04d}"
        # Numéros volontairement factices (série de zéros) et domaine réservé example.com.
        values = {
            "name": self.rng.choice(self.phrases["names"][alphabet]),
            "phone": self.rng.choice((
                f"060000{digits}",
                f"07 00 00 {digits[:2]} {digits[2:]}",
                f"+2126000{digits[0]}{digits}",
            )),
            "cin": f"IA00{digits}",
            "email": f"citoyen{digits}@example.com",
        }
        items = [PiiItem(type=key, value=value) for key, value in values.items()
                 if f"{{{key}}}" in template]
        return template.format(**values), items

    # ---------- Gold ----------

    def _select_gold(self, complaints: list[SyntheticComplaint]) -> None:
        """Choisit 100 cas du test, sans doublon, équilibrés par langue puis par thème."""
        for language, quota in GOLD_QUOTAS.items():
            by_theme: dict[Theme, list[SyntheticComplaint]] = defaultdict(list)
            for item in complaints:
                if (item.split is Split.TEST and item.language is language
                        and item.duplicate_of is None):
                    by_theme[item.labels.theme].append(item)
            for items in by_theme.values():
                self.rng.shuffle(items)
            remaining = quota
            while remaining:
                if not any(by_theme.values()):
                    raise RuntimeError(f"Pas assez de cas de test pour le gold ({language})")
                for items in by_theme.values():
                    if items and remaining:
                        items.pop().is_gold = True
                        remaining -= 1
