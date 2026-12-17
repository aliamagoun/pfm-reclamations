"""Agent Enquêteur : règlements applicables, doublons, historique et signaux faibles."""

import json
from datetime import timedelta

from pydantic import BaseModel

from reclamations.config import DATA_DIR
from reclamations.db import connect
from reclamations.signals.detector import active_signal, recompute

N_ARTICLES = 5
# Bonus de score pour les articles du règlement correspondant au thème classé (réglé sur val).
THEME_BOOST = 0.05
THEME_DOCS = {"voirie": "VOI", "eau_assainissement": "EAU", "eclairage_public": "ECL",
              "dechets": "DEC", "urbanisme": "URB", "nuisances": "NUI", "transport": "TRA",
              "administration": "ADM"}
# Rayon et délai de recherche des candidats doublons, avant tout calcul de similarité.
CANDIDATE_RADIUS_M = 500
CANDIDATE_DAYS = 30
# Seuils des doublons, réglés sur val (evaluation.investigation --tune).
THRESHOLDS_PATH = DATA_DIR / "duplicate_thresholds.json"
DEFAULT_THRESHOLDS = {"similarity": 0.85, "distance_m": 300, "delta_h": 168}


class ArticleHit(BaseModel):
    article: str
    title: str
    content: str
    score: float


class SimilarComplaint(BaseModel):
    id: str
    similarity: float
    distance_m: float | None
    delta_h: float
    status: str
    theme: str | None = None


class InvestigationResult(BaseModel):
    articles: list[ArticleHit]
    duplicate_of: SimilarComplaint | None
    similar: list[SimilarComplaint]
    history_30d: int  # réclamations du même thème dans la commune, 30 jours précédents
    signal: dict | None


def thresholds() -> dict:
    if THRESHOLDS_PATH.exists():
        return json.loads(THRESHOLDS_PATH.read_text("utf-8"))
    return DEFAULT_THRESHOLDS


def search_regulations(conn, complaint_id: str, theme: str | None,
                       k: int = N_ARTICLES) -> list[ArticleHit]:
    """Recherche sémantique, avec un léger bonus pour le règlement du thème classé."""
    prefix = THEME_DOCS.get(theme or "", "-")
    rows = conn.execute(
        """SELECT r.article, r.title, r.content,
                  1 - (r.embedding <=> c.embedding)
                    + CASE WHEN r.article LIKE %s THEN %s ELSE 0 END AS score
           FROM regulations r, complaints c WHERE c.id = %s
           ORDER BY score DESC LIMIT %s""",
        (f"{prefix}-%", THEME_BOOST, complaint_id, k)).fetchall()
    return [ArticleHit(**r) for r in rows]


def find_similar(conn, complaint_id: str, limit: int = 5) -> list[SimilarComplaint]:
    """Réclamations antérieures proches dans l'espace et le temps, triées par similarité.

    Le filtre géographique et temporel passe AVANT la similarité : e5 rapproche davantage deux
    textes de même langue que deux traductions, et un doublon écrit dans une autre langue
    serait sinon évincé par des réclamations sans rapport. Seules les réclamations antérieures
    comptent : un doublon pointe vers le premier signalement.
    """
    rows = conn.execute(
        """SELECT o.id, o.status, 1 - (o.embedding <=> c.embedding) AS similarity,
                  ST_Distance(o.geom, c.geom) AS distance_m,
                  EXTRACT(EPOCH FROM c.created_at - o.created_at) / 3600 AS delta_h, k.theme
           FROM complaints c JOIN complaints o
             ON o.id <> c.id AND o.created_at <= c.created_at
            AND o.created_at > c.created_at - make_interval(days => %s)
            AND ST_DWithin(o.geom, c.geom, %s)
           LEFT JOIN LATERAL (
               SELECT theme FROM classifications WHERE complaint_id = o.id
               ORDER BY (source = 'human') DESC, created_at DESC LIMIT 1) k ON TRUE
           WHERE c.id = %s
           ORDER BY o.embedding <=> c.embedding LIMIT %s""",
        (CANDIDATE_DAYS, CANDIDATE_RADIUS_M, complaint_id, limit)).fetchall()
    return [SimilarComplaint(**r) for r in rows]


def pick_duplicate(similar: list[SimilarComplaint], limits: dict,
                   theme: str | None) -> SimilarComplaint | None:
    """Même thème, assez similaire, assez proche, assez récent."""
    for candidate in similar:  # déjà triés par similarité décroissante
        if (candidate.theme == theme
                and candidate.similarity >= limits["similarity"]
                and candidate.distance_m is not None
                and candidate.distance_m <= limits["distance_m"]
                and candidate.delta_h <= limits["delta_h"]):
            return candidate
    return None


def investigate(complaint_id: str, theme: str) -> InvestigationResult:
    with connect() as conn:
        complaint = conn.execute(
            "SELECT commune, created_at FROM complaints WHERE id = %s", (complaint_id,)).fetchone()
        articles = search_regulations(conn, complaint_id, theme)
        similar = find_similar(conn, complaint_id)
        history = 0
        if complaint["commune"]:
            history = conn.execute(
                """SELECT count(*) AS n FROM complaints c
                   JOIN LATERAL (SELECT theme FROM classifications WHERE complaint_id = c.id
                                 ORDER BY (source = 'human') DESC, created_at DESC LIMIT 1) k
                     ON TRUE
                   WHERE c.commune = %s AND k.theme = %s AND c.id <> %s
                     AND c.created_at BETWEEN %s AND %s""",
                (complaint["commune"], theme, complaint_id,
                 complaint["created_at"] - timedelta(days=30), complaint["created_at"]),
            ).fetchone()["n"]
    signal = None
    if complaint["commune"]:
        # Le thème du nouveau dossier vient d'être classé : on met à jour ses signaux.
        recompute(complaint["commune"], theme)
        signal = active_signal(complaint["commune"], theme, complaint["created_at"].date())
        if signal:
            signal = {**signal, "day": signal["day"].isoformat()}
    return InvestigationResult(
        articles=articles, duplicate_of=pick_duplicate(similar, thresholds(), theme),
        similar=similar[:3], history_30d=history, signal=signal)
