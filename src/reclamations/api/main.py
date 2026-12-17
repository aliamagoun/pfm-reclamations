"""API FastAPI : seule porte d'entrée exposée (via Cloudflare Tunnel) vers le backend.

Lancement : uv run uvicorn reclamations.api.main:app --host 127.0.0.1 --port 8000

Sécurité : clé d'API obligatoire (en-tête X-API-Key), CORS restreint, limite de débit,
taille des requêtes bornée, en-têtes de sécurité, aucune trace d'erreur renvoyée, textes masqués.
"""

import hashlib
import logging
import secrets
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Annotated, Literal

from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from slowapi.util import get_remote_address

from reclamations import audit
from reclamations.api import views
from reclamations.config import Settings, get_settings
from reclamations.db import connect
from reclamations.graph import service
from reclamations.graph.state import HumanDecision
from reclamations.schemas import Language, Sentiment, Service, Theme, Urgency

LABEL_ENUMS = {"theme": Theme, "urgency": Urgency, "service": Service, "sentiment": Sentiment}

logger = logging.getLogger("reclamations.api")
MAX_BODY_BYTES = 64 * 1024
API_KEY_HEADER = "X-API-Key"


def _rate_key(request: Request) -> str:
    """Limite par clé (tout le trafic Vercel partage une IP), sinon par adresse."""
    key = request.headers.get(API_KEY_HEADER)
    if key:
        return "key:" + hashlib.sha256(key.encode()).hexdigest()[:16]
    return get_remote_address(request)


class SubmitRequest(BaseModel):
    text: str = Field(min_length=10, max_length=4000)
    channel: Literal["formulaire", "email", "reseaux_sociaux"] = "formulaire"
    lat: float | None = Field(default=None, ge=27, le=36)  # Maroc, approximativement
    lon: float | None = Field(default=None, ge=-14, le=-1)
    created_at: datetime | None = None  # démonstration uniquement


class SubmitResponse(BaseModel):
    id: str
    status: str


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    api_key = settings.api_key.get_secret_value()
    if len(api_key) < 32:
        raise RuntimeError("API_KEY absente ou trop courte (32 caractères minimum), voir .env")
    origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()]
    limiter = Limiter(key_func=_rate_key, default_limits=[settings.rate_limit_default])

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        # Un dossier resté « en traitement » appartient à un processus arrêté en cours de route.
        with connect() as conn:
            stuck = conn.execute("UPDATE complaints SET status = 'erreur' "
                                 "WHERE status = 'en_traitement' RETURNING id").fetchall()
            for row in stuck:
                audit.append(row["id"], "systeme", "interrompu_au_redemarrage", conn=conn)
        yield

    app = FastAPI(
        title="Réclamations citoyennes", version="1.0", lifespan=lifespan,
        docs_url="/docs" if settings.enable_docs else None, redoc_url=None,
        openapi_url="/openapi.json" if settings.enable_docs else None)
    app.state.limiter = limiter
    app.add_middleware(SlowAPIMiddleware)  # applique la limite par défaut à toutes les routes
    app.add_middleware(
        CORSMiddleware, allow_origins=origins, allow_methods=["GET", "POST"],
        allow_headers=[API_KEY_HEADER, "Content-Type"], allow_credentials=False, max_age=600)

    @app.middleware("http")
    async def guard(request: Request, call_next):
        length = request.headers.get("content-length")
        if length and length.isdigit() and int(length) > MAX_BODY_BYTES:
            return JSONResponse({"detail": "Requête trop volumineuse"}, status_code=413)
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Frame-Options"] = "DENY"
        return response

    @app.exception_handler(RateLimitExceeded)
    async def rate_limited(request: Request, exc: RateLimitExceeded):
        return JSONResponse({"detail": "Trop de requêtes, réessayez plus tard"}, status_code=429)

    @app.exception_handler(Exception)
    async def unexpected(request: Request, exc: Exception):
        # Détails dans les journaux du serveur uniquement : rien n'est renvoyé au client.
        logger.exception("Erreur non gérée sur %s", request.url.path)
        return JSONResponse({"detail": "Erreur interne"}, status_code=500)

    def require_key(request: Request) -> None:
        provided = request.headers.get(API_KEY_HEADER, "")
        if not secrets.compare_digest(provided.encode(), api_key.encode()):
            raise HTTPException(status_code=401, detail="Clé d'API invalide")

    auth = [Depends(require_key)]

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok"}

    @app.post("/v1/complaints", status_code=202, dependencies=auth,
              response_model=SubmitResponse)
    @limiter.limit(settings.rate_limit_submit)
    def submit(request: Request, body: SubmitRequest, tasks: BackgroundTasks):
        """Le traitement (10 à 30 s) se poursuit après la réponse : interroger le statut."""
        if body.created_at and not settings.demo_allow_backdate:
            raise HTTPException(422, "created_at n'est pas autorisé")
        complaint_id, text_masked = service.create(
            body.text, body.channel, body.lat, body.lon, body.created_at)
        tasks.add_task(_process_safely, complaint_id, text_masked)
        return SubmitResponse(id=complaint_id, status="en_traitement")

    @app.get("/v1/complaints/{complaint_id}", dependencies=auth)
    def detail(request: Request, complaint_id: str):
        result = views.complaint_detail(complaint_id)
        if result is None:
            raise HTTPException(404, "Dossier introuvable")
        return result

    @app.get("/v1/queue", dependencies=auth)
    def queue(request: Request):
        return service.pending()

    @app.post("/v1/complaints/{complaint_id}/review", dependencies=auth)
    def review(request: Request, complaint_id: str, decision: HumanDecision):
        try:
            service.resume(complaint_id, decision)
        except service.ReviewError as error:
            raise HTTPException(409, str(error)) from error
        return views.complaint_detail(complaint_id)

    @app.get("/v1/map", dependencies=auth)
    def map_points(request: Request, commune: str | None = None, theme: str | None = None,
                   status: str | None = None, since: str | None = None,
                   until: str | None = None):
        return views.map_points(commune, theme, status, since, until)

    @app.get("/v1/taxonomy", dependencies=auth)
    def taxonomy(request: Request):
        """Valeurs autorisées, tirées de schemas.py (seule source de la taxonomie)."""
        return {"labels": {field: [v.value for v in enum] for field, enum in LABEL_ENUMS.items()},
                "languages": [v.value for v in Language],
                "statuses": ["en_traitement", "a_valider", "validee", "rejetee", "erreur",
                             "historique"]}

    @app.get("/v1/signals", dependencies=auth)
    def signals(request: Request):
        return views.signals()

    @app.get("/v1/kpi", dependencies=auth)
    def kpi(request: Request):
        return views.kpi()

    @app.get("/v1/audit", dependencies=auth)
    def audit_log(request: Request, complaint_id: str | None = None,
                  limit: Annotated[int, Query(ge=1, le=500)] = 100):
        return views.audit_entries(complaint_id, limit)

    return app


def _process_safely(complaint_id: str, text_masked: str) -> None:
    try:
        service.process(complaint_id, text_masked)
    except Exception:
        # Statut « erreur » et entrée d'audit déjà écrits par le service.
        logger.exception("Traitement impossible pour %s", complaint_id)


def __getattr__(name: str):
    # `uvicorn reclamations.api.main:app` : l'application est créée au premier accès, ce qui
    # permet d'importer ce module (tests) sans clé d'API configurée.
    if name == "app":
        return create_app()
    raise AttributeError(name)
