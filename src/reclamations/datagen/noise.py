"""Bruit par règles : imite les fautes et raccourcis courants, sans changer le sens."""

import random
import re
import unicodedata

from reclamations.schemas import Language

_PLACEHOLDER = re.compile(r"(\{\w+\})")

_FR_SHORTCUTS = {
    "beaucoup": "bcp",
    "toujours": "tjrs",
    "Bonjour": "bjr",
    "quand": "qd",
    "jours": "jrs",
    "nous": "ns",
    "vous": "vs",
}
# Graphies concurrentes en arabizi. « 9 » et « 7 » portent du sens et ne sont remplacés
# que par leurs équivalents usuels.
_LATN_VARIANTS = {"ch": "sh", "ou": "o", "9": "q", "7": "h", "kh": "5"}


def add_noise(text: str, language: Language, rng: random.Random) -> str:
    """Applique un bruit propre à la langue, sans toucher aux marqueurs comme {lieu}."""
    rules = {
        Language.FR: _noise_fr,
        Language.AR: _noise_arabic,
        Language.DARIJA_AR: _noise_arabic,
        Language.DARIJA_LATN: _noise_latn,
    }[language]
    choices = [rng.random() for _ in range(4)]  # mêmes décisions pour tout le texte
    pieces = _PLACEHOLDER.split(text)
    return "".join(p if _PLACEHOLDER.fullmatch(p) else rules(p, choices, rng) for p in pieces)


def _noise_fr(text: str, choices: list[float], rng: random.Random) -> str:
    if choices[0] < 0.25:
        text = strip_accents(text)
    if choices[1] < 0.15:
        for word, shortcut in _FR_SHORTCUTS.items():
            text = re.sub(rf"\b{word}\b", shortcut, text)
    if choices[2] < 0.20:
        text = text.lower()
    if choices[3] < 0.25:
        text = _swap_letters(text, rng)
    return text


def _noise_arabic(text: str, choices: list[float], rng: random.Random) -> str:
    if choices[0] < 0.35:
        text = re.sub("[أإآ]", "ا", text)
    if choices[1] < 0.20:
        text = re.sub(r"ة\b", "ه", text)
    if choices[2] < 0.20:
        text = re.sub("[.،]", "", text)
    if choices[3] < 0.15:
        text = _swap_letters(text, rng)
    return text


def _noise_latn(text: str, choices: list[float], rng: random.Random) -> str:
    # Au plus deux graphies modifiées : au-delà, le texte deviendrait illisible.
    for choice in choices[:2]:
        if choice < 0.35:
            source, target = rng.choice(list(_LATN_VARIANTS.items()))
            text = text.replace(source, target)
    if choices[2] < 0.20:
        text = re.sub("[.,]", "", text)
    return text


def strip_accents(text: str) -> str:
    decomposed = unicodedata.normalize("NFD", text)
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def _swap_letters(text: str, rng: random.Random) -> str:
    """Intervertit deux lettres intérieures d'un mot long (faute de frappe)."""
    words = [m for m in re.finditer(r"\w{6,}", text) if m.group().isalpha()]
    if not words:
        return text
    match = rng.choice(words)
    index = rng.randrange(match.start() + 1, match.end() - 2)
    return text[:index] + text[index + 1] + text[index] + text[index + 2:]
