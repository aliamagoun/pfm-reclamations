"""État partagé du graphe.

Il est persisté par le checkpointer : jamais de texte non masqué. Les sous-objets y sont stockés
en dictionnaires JSON (model_dump), pour une sérialisation simple et stable entre versions.
"""

import operator
from typing import Annotated, Literal, TypedDict

from pydantic import BaseModel, Field, model_validator

from reclamations.schemas import Labels


class HumanDecision(BaseModel):
    """Décision de l'agent municipal, transmise à la reprise du graphe."""

    action: Literal["accept", "edit", "reject"]  # reject : le brouillon est écarté
    final_body: str | None = None  # obligatoire pour « edit »
    reason: str | None = None
    corrections: dict[str, str] = Field(default_factory=dict)  # champ -> valeur corrigée
    duration_s: float | None = None
    reviewer: str = "agent"

    @model_validator(mode="after")
    def _check(self) -> "HumanDecision":
        if self.action == "edit" and not (self.final_body or "").strip():
            raise ValueError("Une modification exige le texte final")
        for field, value in self.corrections.items():
            if field not in Labels.model_fields:
                raise ValueError(f"Champ inconnu : {field}")
            Labels.model_fields[field].annotation(value)  # lève une erreur si hors taxonomie
        return self


class ComplaintState(TypedDict, total=False):
    complaint_id: str
    text_masked: str
    language: str
    location: dict | None
    injection: dict
    triage: dict | None  # TriageResult
    investigation: dict | None  # InvestigationResult
    draft: dict | None  # DraftOutput
    draft_version: int
    draft_checked: bool
    quality_issues: list[str]
    revision_count: int
    flags: list[str]  # points d'attention pour l'agent municipal
    next: str
    review: dict | None  # HumanDecision
    route_reasons: Annotated[list[str], operator.add]
