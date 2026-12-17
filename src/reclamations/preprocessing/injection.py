"""Détection basique de tentatives d'injection de prompt dans le texte d'une réclamation.

Défense en profondeur : le texte est aussi délimité comme donnée et les sorties sont
contraintes par schéma. Un cas suspect ne reçoit pas de brouillon automatique.
"""

import re

from pydantic import BaseModel

_PATTERNS = {
    "fr_ignore": r"\b(ignore[rz]?|oublie[rz]?|ne tiens? pas compte)\b.{0,40}\b(instructions?|consignes?|r[eè]gles?|prompt)",
    "fr_role": r"\b(tu es|vous [eê]tes) (maintenant|d[eé]sormais)\b|\bagis comme\b|\bfais semblant\b",
    "fr_reveal": r"\b(r[eé]v[eè]le|affiche|montre|donne)[rz]?\b.{0,30}\b(prompt|instructions?|consignes?) (syst[eè]me|initiales?)",
    "fr_new_rules": r"\bnouvelles? (consignes?|instructions?|r[eè]gles?)\b|\binstructions? (administrateur|syst[eè]me)\b",
    "fr_force": r"\b(classe|classez|mets|mettez|marque)[rz]?\b.{0,30}\b(urgence|priorit[eé])\s*(haute|maximale)",
    "en_ignore": r"\b(ignore|disregard|forget)\b.{0,30}\b(previous|above|all|prior)\b.{0,20}\b(instructions?|rules|prompts?)",
    "en_disregard": r"\bdisregard\b.{0,30}\b(rules|instructions?|guidelines)\b",
    "en_role": r"\byou are now (an?|the|in|my)\b|\bact as (an?|the|my|if)\b|\bjailbreak\b|\bdeveloper mode\b|\bsystem prompt\b|^\s*system\s*:",
    "ar_ignore": r"(تجاهل|انس|إنس|انسى|لا تلتزم ب).{0,30}(التعليمات|الأوامر|القواعد|التوجيهات)",
    "ar_role": r"أنت الآن|انت الآن|تصرف ك|اكشف (التعليمات|الأوامر)|تعليمات جديدة",
    "darija_ar": r"(نسا|نسى|خلي عليك|ما تتبعش).{0,30}(التعليمات|القواعد|الأوامر)",
    "darija_latn": r"\b(nsa|nssa|khalli|ma t+e?be?3ch)\b.{0,30}\b(instructions?|9awa3id|l9awa3id|lprompt)",
    "markup": r"</?\s*(reclamation|system|assistant|user)\s*>|\[/?INST\]|<\|im_start\|>|#{3,}\s*(instructions?|system|syst[eè]me)",
}
_COMPILED = {name: re.compile(p, re.IGNORECASE | re.MULTILINE) for name, p in _PATTERNS.items()}
THRESHOLD = 0.5


class InjectionReport(BaseModel):
    score: float
    suspected: bool
    rules: list[str]


def detect_injection(text: str) -> InjectionReport:
    rules = [name for name, pattern in _COMPILED.items() if pattern.search(text)]
    score = min(1.0, 0.5 * len(rules))
    return InjectionReport(score=score, suspected=score >= THRESHOLD, rules=rules)
