"""Agent Superviseur : règles explicites, chacune identifiée par un code journalisé.

Ordre de traitement : Trieur, puis Enquêteur, puis Rédacteur (sauf injection suspectée), puis
contrôle qualité du brouillon (une réécriture au maximum), puis validation humaine.
"""

import re

from reclamations.preprocessing.language import detect_language
from reclamations.preprocessing.pii import mask_pii
from reclamations.schemas import Language

MAX_REVISIONS = 1
LOW_CONFIDENCE = 0.5
MIN_WORDS, MAX_WORDS = 40, 300
ARTICLE_CODE = re.compile(r"\b[A-Z]{3}-\d+\b")

RULES = {
    "SUP-TRI": "Pas encore de classement : appel du Trieur.",
    "SUP-ENQ": "Pas encore d'enquête : appel de l'Enquêteur.",
    "SUP-INJ": "Injection suspectée : pas de brouillon automatique, examen humain direct.",
    "SUP-RED": "Pas encore de brouillon : appel du Rédacteur.",
    "SUP-REV": "Brouillon non conforme : une réécriture demandée au Rédacteur.",
    "SUP-QKO": "Brouillon encore non conforme après réécriture : transmis avec ses défauts.",
    "SUP-QOK": "Brouillon conforme : transmis pour validation humaine.",
    "FLAG-CONF": "Confiance faible ou désaccord LLM / classifieur sur un champ.",
    "FLAG-DUP": "Doublon probable d'un dossier existant.",
    "FLAG-SIG": "Signal faible en cours dans la commune pour ce thème.",
    "FLAG-URG": "Urgence haute : à traiter en priorité.",
    "FLAG-GEO": "Lieu non reconnu : à préciser.",
    "FLAG-TBD": "Injection suspectée : urgence ou sentiment à déterminer par l'agent.",
    "SEC-INJ": "Injection suspectée : urgence et sentiment du LLM ignorés (classifieur seul).",
}


def quality_issues(draft: dict, investigation: dict, language: str) -> list[str]:
    """Contrôles automatiques du brouillon ; chaque défaut est décrit pour le Rédacteur."""
    issues = []
    body = draft["body"]
    available = {a["article"] for a in investigation["articles"]}
    cited_in_text = set(ARTICLE_CODE.findall(body))
    # La liste peut contenir « art. URB-4 » : seul le code compte.
    cited_in_list = {code for c in draft["citations"] for code in ARTICLE_CODE.findall(c)}
    if not cited_in_list or not cited_in_text:
        issues.append("aucun article cité dans le texte")
    if unknown := (cited_in_text | cited_in_list) - available:
        issues.append(f"articles cités non fournis : {', '.join(sorted(unknown))}")
    expected = {Language.FR} if language == Language.FR else {Language.AR, Language.DARIJA_AR}
    if detect_language(body) not in expected:
        issues.append("la réponse n'est pas dans la langue demandée")
    if re.search(r"\[(NOM|TEL|CIN|EMAIL)\]", body) or \
            mask_pii(body, Language(language)).text != body:
        issues.append("la réponse contient une donnée personnelle ou une balise de masquage")
    words = len(body.split())
    if not MIN_WORDS <= words <= MAX_WORDS:
        issues.append(f"longueur inadaptée ({words} mots)")
    return issues


def attention_flags(state: dict) -> list[str]:
    flags = []
    triage, investigation = state.get("triage"), state.get("investigation")
    if triage and (triage["disagreements"]
                   or min(triage["confidence"].values()) < LOW_CONFIDENCE):
        flags.append("FLAG-CONF")
    if investigation and investigation["duplicate_of"]:
        flags.append("FLAG-DUP")
    if investigation and investigation["signal"]:
        flags.append("FLAG-SIG")
    # Une urgence « à déterminer » ne doit pas être présentée comme prioritaire.
    if triage and triage["labels"]["urgency"] == "haute" \
            and "urgency" not in triage.get("to_confirm", []):
        flags.append("FLAG-URG")
    if not state.get("location"):
        flags.append("FLAG-GEO")
    if triage and triage.get("to_confirm"):
        flags.append("FLAG-TBD")
    return flags


def decide(state: dict) -> tuple[str, list[str], dict]:
    """Renvoie (nœud suivant, codes de règles appliquées, mises à jour de l'état)."""
    if not state.get("triage"):
        return "trieur", ["SUP-TRI"], {}
    if not state.get("investigation"):
        return "enqueteur", ["SUP-ENQ"], {}
    flags = attention_flags(state)
    if state["injection"]["suspected"]:
        return "human_review", ["SUP-INJ", *flags], {"flags": flags}
    if not state.get("draft"):
        return "redacteur", ["SUP-RED"], {}
    if not state.get("draft_checked"):
        issues = quality_issues(state["draft"], state["investigation"], state["language"])
        if issues and state.get("revision_count", 0) < MAX_REVISIONS:
            return "redacteur", ["SUP-REV"], {"quality_issues": issues}
        code = "SUP-QKO" if issues else "SUP-QOK"
        return "human_review", [code, *flags], {
            "quality_issues": issues, "draft_checked": True, "flags": flags}
    return "human_review", flags, {"flags": flags}
