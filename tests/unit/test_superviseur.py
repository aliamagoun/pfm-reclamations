"""Règles du Superviseur et contrôle qualité des brouillons, sans LLM ni base."""

import pytest

from reclamations.agents.superviseur import decide, quality_issues

TRIAGE = {"labels": {"theme": "voirie", "urgency": "moyenne", "service": "travaux_voirie",
                     "sentiment": "neutre"},
          "confidence": dict.fromkeys(("theme", "urgency", "service", "sentiment"), 0.9),
          "disagreements": []}
INVESTIGATION = {"articles": [{"article": "VOI-2"}, {"article": "REC-2"}], "duplicate_of": None,
                 "signal": None}
BODY = ("Madame, Monsieur, nous avons bien reçu votre réclamation n° C-1 concernant un trou dans "
        "la chaussée. Conformément au règlement (art. VOI-2), un danger immédiat est balisé sous "
        "24 heures et la réparation est faite sous 15 jours. Nous vous remercions de votre "
        "signalement et restons à votre écoute. Service des travaux de voirie, Commune de Azilal.")
DRAFT = {"body": BODY, "citations": ["art. VOI-2"]}
BASE = {"complaint_id": "C-1", "language": "fr", "location": {"commune": "Azilal"},
        "injection": {"suspected": False}}


def test_agents_are_called_in_order():
    assert decide(BASE)[:2] == ("trieur", ["SUP-TRI"])
    assert decide({**BASE, "triage": TRIAGE})[:2] == ("enqueteur", ["SUP-ENQ"])
    state = {**BASE, "triage": TRIAGE, "investigation": INVESTIGATION}
    assert decide(state)[:2] == ("redacteur", ["SUP-RED"])
    assert decide({**state, "draft": DRAFT}) == (
        "human_review", ["SUP-QOK"], {"quality_issues": [], "draft_checked": True, "flags": []})


def test_injection_skips_the_draft():
    state = {**BASE, "triage": TRIAGE, "investigation": INVESTIGATION,
             "injection": {"suspected": True}}
    assert decide(state)[0] == "human_review" and "SUP-INJ" in decide(state)[1]


def test_bad_draft_is_rewritten_once_then_sent_with_its_issues():
    state = {**BASE, "triage": TRIAGE, "investigation": INVESTIGATION,
             "draft": {"body": "Merci [NOM].", "citations": []}}
    next_node, codes, updates = decide(state)
    assert (next_node, codes) == ("redacteur", ["SUP-REV"]) and updates["quality_issues"]
    next_node, codes, updates = decide({**state, "revision_count": 1})
    assert (next_node, codes[0]) == ("human_review", "SUP-QKO") and updates["quality_issues"]


@pytest.mark.parametrize(("draft", "issue"), [
    ({"body": BODY.replace("VOI-2", "VOI-9"), "citations": ["VOI-9"]}, "non fournis"),
    ({"body": BODY.replace("(art. VOI-2)", ""), "citations": []}, "aucun article"),
    ({"body": BODY + " Appelez le 0612345678.", "citations": ["VOI-2"]}, "donnée personnelle"),
    ({"body": BODY + " Bonjour [NOM].", "citations": ["VOI-2"]}, "donnée personnelle"),
    ({"body": "Merci (VOI-2).", "citations": ["VOI-2"]}, "longueur"),
])
def test_quality_issues(draft, issue):
    assert any(issue in found for found in quality_issues(draft, INVESTIGATION, "fr"))


def test_language_check():
    issues = quality_issues(DRAFT, INVESTIGATION, "ar")
    assert "la réponse n'est pas dans la langue demandée" in issues


def test_flags():
    triage = {**TRIAGE, "disagreements": ["theme"],
              "labels": {**TRIAGE["labels"], "urgency": "haute"}}
    investigation = {**INVESTIGATION, "duplicate_of": {"id": "R-1"}, "signal": {"count": 5}}
    state = {**BASE, "location": None, "triage": triage, "investigation": investigation,
             "draft": DRAFT}
    assert set(decide(state)[2]["flags"]) == {
        "FLAG-CONF", "FLAG-DUP", "FLAG-SIG", "FLAG-URG", "FLAG-GEO"}


def test_urgency_to_confirm_is_not_prioritised():
    triage = {**TRIAGE, "labels": {**TRIAGE["labels"], "urgency": "haute"},
              "to_confirm": ["urgency"]}
    state = {**BASE, "triage": triage, "investigation": INVESTIGATION,
             "injection": {"suspected": True}}
    flags = decide(state)[2]["flags"]
    assert "FLAG-TBD" in flags and "FLAG-URG" not in flags
