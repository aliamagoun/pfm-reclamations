"""Masquage des données personnelles avec Microsoft Presidio et des règles marocaines.

Remplace noms, téléphones, CIN et e-mails par des balises. Les noms sont repérés par spaCy en
français seulement ; en arabe et en Darija, par des règles de contexte (« smiti », « اسمي »).
"""

import re
from functools import lru_cache

from presidio_analyzer import AnalyzerEngine, Pattern, PatternRecognizer, RecognizerRegistry
from presidio_analyzer.nlp_engine import NlpEngineProvider
from presidio_analyzer.predefined_recognizers import SpacyRecognizer
from pydantic import BaseModel

from reclamations.preprocessing.gazetteer import load_places, normalize
from reclamations.schemas import Language

TAGS = {"MA_EMAIL": "[EMAIL]", "MA_CIN": "[CIN]", "MA_PHONE": "[TEL]",
        "CONTEXT_NAME": "[NOM]", "PERSON": "[NOM]"}
# En cas de chevauchement, le premier de la liste l'emporte.
_PRIORITY = list(TAGS)

_EMAIL = r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"
# Pas de \b à gauche : une lettre arabe peut être collée au numéro (« وIA123456 »).
_CIN = r"(?<![A-Za-z0-9])[A-Za-z]{1,2}\d{5,7}(?!\d)"
_PHONE = r"(?<!\d)(?:(?:\+|00)\s?212[\s.-]?(?:\(?0\)?)?|0)[\s.-]?[5-8](?:[\s.-]?\d){8}(?!\d)"

# Mots qui suivent un nom sans en faire partie.
_STOP_LATN = (r"(?:w|o|ou|et|f|fi|mn|men|mon|ma|nemra|tel|tél|cin|la|le|je|j|3ndi|ana|saken|sakna"
              r"|3ayto|habitant|numéro|numero)\b")
_STOP_AR = r"(?:و(?:ال|رقم|هات|أنا|انا|عند|أسكن|اسكن|ساكن|بطاق|لاكارط|نمر)|من|في|رقم|الساكن)"
_NAME_LATN = rf"[^\W\d_][\w'’-]+(?:\s+(?!{_STOP_LATN})[^\W\d_][\w'’-]+)?"
_NAME_AR = rf"[\u0621-\u064a]{{2,}}(?:\s+(?!{_STOP_AR})[\u0621-\u064a]{{2,}})?"
_CONTEXT_NAMES = [
    rf"(?<=je m'appelle )(?:(?:m\.|mme|monsieur|madame)\s+)?{_NAME_LATN}",
    rf"(?<=je m’appelle ){_NAME_LATN}",
    rf"(?<=mon nom est ){_NAME_LATN}",
    rf"\b(?<=smiti ){_NAME_LATN}",
    rf"\b(?<=smiyti ){_NAME_LATN}",
    rf"(?<=سميتي ){_NAME_AR}",
    rf"(?<=اسمي ){_NAME_AR}",
    rf"(?<=إسمي ){_NAME_AR}",
    rf"(?<=الاسم ){_NAME_AR}",
]
_ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")


class MaskedText(BaseModel):
    text: str
    counts: dict[str, int]  # par balise ; aucune valeur d'origine n'est conservée


@lru_cache
def _analyzer() -> AnalyzerEngine:
    nlp_engine = NlpEngineProvider(nlp_configuration={
        "nlp_engine_name": "spacy",
        "models": [{"lang_code": "fr", "model_name": "fr_core_news_md"}],
        "ner_model_configuration": {
            "model_to_presidio_entity_mapping": {"PER": "PERSON"},
            "labels_to_ignore": ["LOC", "ORG", "MISC"],
        },
    }).create_engine()
    registry = RecognizerRegistry(supported_languages=["fr"])
    for entity, patterns in {"MA_EMAIL": [_EMAIL], "MA_CIN": [_CIN], "MA_PHONE": [_PHONE],
                             "CONTEXT_NAME": _CONTEXT_NAMES}.items():
        registry.add_recognizer(PatternRecognizer(
            supported_entity=entity,
            supported_language="fr",
            patterns=[Pattern(f"{entity}_{i}", regex, 0.9) for i, regex in enumerate(patterns)],
            global_regex_flags=re.IGNORECASE,
        ))
    registry.add_recognizer(
        SpacyRecognizer(supported_language="fr", supported_entities=["PERSON"]))
    return AnalyzerEngine(
        registry=registry, nlp_engine=nlp_engine, supported_languages=["fr"])


@lru_cache
def _place_words() -> frozenset[str]:
    names = {n for p in load_places() for n in (p.commune, p.quartier)}
    return frozenset(w for n in names for w in normalize(n).split()) | {"quartier"}


def _is_plausible_person(value: str) -> bool:
    """Écarte les faux positifs de spaCy : mots isolés, sans majuscule, ou lieux connus."""
    if not all(word[0].isupper() for word in value.split()):
        return False
    words = normalize(value).split()
    return len(words) >= 2 and not any(w in _place_words() for w in words)


def mask_pii(text: str, language: Language) -> MaskedText:
    entities = [e for e in TAGS if e != "PERSON" or language is Language.FR]
    # Conversion des chiffres arabes à longueur constante : les positions restent valables.
    results = _analyzer().analyze(
        text.translate(_ARABIC_DIGITS), language="fr", entities=entities)
    results = [r for r in results
               if r.entity_type != "PERSON" or _is_plausible_person(text[r.start:r.end])]
    results.sort(key=lambda r: (_PRIORITY.index(r.entity_type), r.start))

    kept = []
    for result in results:
        if all(result.end <= k.start or result.start >= k.end for k in kept):
            kept.append(result)
    counts: dict[str, int] = {}
    for result in sorted(kept, key=lambda r: r.start, reverse=True):
        tag = TAGS[result.entity_type]
        counts[tag] = counts.get(tag, 0) + 1
        text = text[:result.start] + tag + text[result.end:]
    return MaskedText(text=text, counts=counts)
