"""Doublures des agents LLM, partagées par les tests du graphe et de l'API."""

import pytest

from reclamations.agents.enqueteur import InvestigationResult
from reclamations.agents.redacteur import DraftOutput
from reclamations.graph import nodes
from reclamations.schemas import Labels, TriageResult

LABELS = Labels(theme="voirie", urgency="haute", service="travaux_voirie", sentiment="neutre")
BODY = ("Madame, Monsieur, nous accusons réception de votre réclamation relative à un trou sur "
        "la chaussée. Conformément au règlement (art. VOI-2), un danger immédiat est balisé "
        "sous 24 heures et la réparation intervient sous 15 jours. Nos équipes interviendront "
        "dans ces délais. Service des travaux de voirie, Commune de Azilal.")


@pytest.fixture
def fake_agents(monkeypatch):
    calls = []

    def fake_triage(text, language, vector, **kwargs):
        calls.append(("triage", text))
        return TriageResult(labels=LABELS, confidence=dict.fromkeys(Labels.model_fields, 0.9),
                            disagreements=[], example_ids=[], model="fake")

    def fake_investigate(complaint_id, theme):
        return InvestigationResult(
            articles=[{"article": "VOI-2", "title": "t", "content": "c", "score": 0.9}],
            duplicate_of=None, similar=[], history_30d=0, signal=None)

    monkeypatch.setattr(nodes, "triage", fake_triage)
    monkeypatch.setattr(nodes, "investigate", fake_investigate)
    monkeypatch.setattr(nodes, "write_draft",
                        lambda *a, **k: DraftOutput(body=BODY, citations=["VOI-2"]))
    return calls


