"""Taxonomie et modèles partagés. Source unique des valeurs autorisées."""

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, Field


class Language(StrEnum):
    FR = "fr"
    AR = "ar"
    DARIJA_AR = "darija_ar"
    DARIJA_LATN = "darija_latn"


class Theme(StrEnum):
    VOIRIE = "voirie"
    EAU = "eau_assainissement"
    ECLAIRAGE = "eclairage_public"
    DECHETS = "dechets"
    URBANISME = "urbanisme"
    NUISANCES = "nuisances"
    TRANSPORT = "transport"
    ADMINISTRATION = "administration"


class Urgency(StrEnum):
    FAIBLE = "faible"
    MOYENNE = "moyenne"
    HAUTE = "haute"


class Service(StrEnum):
    """Le service n'est pas déductible du seul thème (voir docs/guide_annotation.md)."""

    TRAVAUX_VOIRIE = "travaux_voirie"
    EAU = "eau_assainissement"
    ECLAIRAGE = "eclairage"
    PROPRETE = "proprete"
    URBANISME = "urbanisme"
    POLICE_ADMINISTRATIVE = "police_administrative"
    ETAT_CIVIL_ACCUEIL = "etat_civil_accueil"


class Sentiment(StrEnum):
    NEUTRE = "neutre"
    MECONTENT = "mecontent"
    EN_COLERE = "en_colere"


class Split(StrEnum):
    TRAIN = "train"
    VAL = "val"
    TEST = "test"


class Labels(BaseModel):
    theme: Theme
    urgency: Urgency
    service: Service
    sentiment: Sentiment


class TriageResult(BaseModel):
    """Décision du Trieur, avec de quoi l'expliquer."""

    labels: Labels
    confidence: dict[str, float]  # score fusionné de la valeur retenue, par champ
    disagreements: list[str]  # champs où le LLM et le classifieur divergent
    example_ids: list[str]  # exemples few-shot montrés au LLM
    model: str
    # Injection suspectée : champs pris au classifieur seul, et ceux qu'un humain doit fixer.
    overridden: list[str] = []
    to_confirm: list[str] = []


class PiiItem(BaseModel):
    """Donnée personnelle fictive insérée, conservée pour mesurer le rappel du masquage."""

    type: str
    value: str


class SyntheticComplaint(BaseModel):
    id: str
    channel: str
    language: Language
    text: str
    labels: Labels
    commune: str
    quartier: str
    lat: float
    lon: float
    created_at: datetime
    split: Split
    concept: str  # groupe de gabarit : jamais partagé entre deux splits
    expected_article: str  # article attendu, pour mesurer le rappel@5 du RAG
    duplicate_of: str | None = None
    spike_id: str | None = None
    is_gold: bool = False
    pii: list[PiiItem] = Field(default_factory=list)
