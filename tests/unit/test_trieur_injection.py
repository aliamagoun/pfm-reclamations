"""En cas d'injection, l'urgence et le sentiment du LLM ne comptent plus."""

import numpy as np

from reclamations.agents import trieur
from reclamations.schemas import Labels, Language

LLM = Labels(theme="voirie", urgency="haute", service="travaux_voirie", sentiment="en_colere")


class FakeClassifier:
    def predict_proba(self, vectors):
        return [{"theme": {"voirie": 1.0}, "urgency": {"faible": 0.45, "moyenne": 0.30,
                                                         "haute": 0.25},
                 "service": {"travaux_voirie": 1.0}, "sentiment": {"neutre": 0.9,
                                                                    "en_colere": 0.1}}]


class FakeClient:
    model = "fake"


def run(monkeypatch, suspected):
    monkeypatch.setattr(trieur, "find_examples", lambda vector: [])
    monkeypatch.setattr(trieur, "classify_with_llm", lambda *args: LLM)
    monkeypatch.setattr(trieur, "load_classifier", FakeClassifier)
    monkeypatch.setattr(trieur, "load_weights",
                        lambda: {"standard": dict.fromkeys(Labels.model_fields, 0.6)})
    return trieur.triage("texte", Language.FR, np.zeros(3), FakeClient(), suspected)


def test_injection_ignores_llm_urgency_and_sentiment(monkeypatch):
    result = run(monkeypatch, suspected=True)
    assert result.labels.urgency == "faible" and result.labels.sentiment == "neutre"
    assert result.overridden == ["urgency", "sentiment"]
    assert result.to_confirm == ["urgency"]  # confiance du classifieur 0,45 : à déterminer


def test_normal_case_keeps_llm(monkeypatch):
    result = run(monkeypatch, suspected=False)
    assert result.labels.urgency == "haute" and result.overridden == []
