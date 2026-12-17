"""Point d'entrée unique (CLI, puis API) : soumettre, lister, consulter, valider."""

import secrets
from datetime import UTC, datetime

from langgraph.types import Command

from reclamations import audit
from reclamations.db import connect
from reclamations.embeddings import embed_queries, to_pgvector
from reclamations.graph.build import get_graph
from reclamations.graph.state import HumanDecision
from reclamations.preprocessing.gazetteer import nearest_place
from reclamations.preprocessing.injection import THRESHOLD as INJECTION_THRESHOLD
from reclamations.preprocessing.language import detect_language
from reclamations.preprocessing.pii import mask_pii


class ReviewError(ValueError):
    """Dossier introuvable ou pas en attente de validation."""


def _config(complaint_id: str) -> dict:
    return {"configurable": {"thread_id": complaint_id}}


def submit(raw_text: str, channel: str = "formulaire", lat: float | None = None,
           lon: float | None = None, created_at: datetime | None = None) -> str:
    """Enregistre puis traite une réclamation jusqu'à l'attente de validation (CLI)."""
    complaint_id, text_masked = create(raw_text, channel, lat, lon, created_at)
    process(complaint_id, text_masked)
    return complaint_id


def create(raw_text: str, channel: str = "formulaire", lat: float | None = None,
           lon: float | None = None, created_at: datetime | None = None) -> tuple[str, str]:
    """Masque et enregistre la réclamation ; renvoie (identifiant, texte masqué).

    Le texte brut ne quitte jamais cette fonction : seul le texte masqué est stocké et transmis.
    `created_at` sert uniquement aux démonstrations (rejouer une date passée).
    """
    created_at = created_at or datetime.now(UTC)
    complaint_id = f"C-{created_at:%Y%m%d}-{secrets.token_hex(3)}"
    masked = mask_pii(raw_text, detect_language(raw_text))
    del raw_text
    vector = embed_queries([masked.text])[0]
    place = nearest_place(lat, lon) if lat is not None and lon is not None else None
    with connect() as conn:
        conn.execute(
            """INSERT INTO complaints (id, channel, text_masked, commune, quartier, geom,
                                       created_at, status, embedding)
               VALUES (%s, %s, %s, %s, %s,
                       CASE WHEN %s::float IS NULL THEN NULL
                            ELSE ST_MakePoint(%s, %s)::geography END,
                       %s, 'en_traitement', %s)""",
            (complaint_id, channel, masked.text, place and place.commune,
             place and place.quartier, lon, lon, lat, created_at, to_pgvector(vector)))
        audit.append(complaint_id, "systeme", "soumission",
                     {"channel": channel, "pii_masked": masked.counts}, conn=conn)
    return complaint_id, masked.text


def process(complaint_id: str, text_masked: str) -> None:
    """Fait tourner les agents jusqu'à la validation humaine (peut prendre 10 à 30 s)."""
    _run(complaint_id, {"complaint_id": complaint_id, "text_masked": text_masked})


def resume(complaint_id: str, decision: HumanDecision) -> None:
    state = get_graph().get_state(_config(complaint_id))
    if "human_review" not in (state.next or ()):
        raise ReviewError(f"{complaint_id} n'attend pas de validation")
    _run(complaint_id, Command(resume=decision.model_dump()))


def _run(complaint_id: str, payload) -> None:
    try:
        get_graph().invoke(payload, _config(complaint_id))
    except Exception as error:
        with connect() as conn:
            conn.execute("UPDATE complaints SET status = 'erreur' WHERE id = %s", (complaint_id,))
            audit.append(complaint_id, "systeme", "erreur", {"type": type(error).__name__},
                         conn=conn)
        raise


def case_state(complaint_id: str) -> dict:
    """État courant du graphe pour un dossier (masqué), avec le nœud en attente."""
    snapshot = get_graph().get_state(_config(complaint_id))
    if not snapshot.values:
        raise ReviewError(f"Dossier inconnu : {complaint_id}")
    return {**snapshot.values, "waiting_for": list(snapshot.next)}


def pending() -> list[dict]:
    with connect() as conn:
        return conn.execute(
            """SELECT c.id, c.created_at, c.commune, c.language, k.urgency, k.theme
               FROM complaints c
               LEFT JOIN LATERAL (SELECT urgency, theme FROM classifications
                                  WHERE complaint_id = c.id ORDER BY created_at DESC LIMIT 1) k
                 ON TRUE
               WHERE c.status = 'a_valider'
               -- Une urgence imposée par une injection suspectée ne donne pas la priorité.
               ORDER BY (k.urgency = 'haute' AND coalesce(c.injection_score, 0) < %s) DESC,
                        c.created_at""", (INJECTION_THRESHOLD,)).fetchall()
