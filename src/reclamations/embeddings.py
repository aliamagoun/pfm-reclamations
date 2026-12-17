"""Embeddings e5 multilingues, calculés sur CPU pour laisser la VRAM à Ollama."""

from functools import lru_cache

import numpy as np
from sentence_transformers import SentenceTransformer

from reclamations.config import get_settings


@lru_cache
def _model() -> SentenceTransformer:
    return SentenceTransformer(get_settings().embedding_model, device="cpu")


def embed_queries(texts: list[str]) -> np.ndarray:
    """Réclamations (comparées entre elles ou utilisées comme requêtes)."""
    return _embed(texts, "query: ")


def embed_passages(texts: list[str]) -> np.ndarray:
    """Articles de règlement."""
    return _embed(texts, "passage: ")


def _embed(texts: list[str], prefix: str) -> np.ndarray:
    # Les préfixes sont exigés par e5 : sans eux, la qualité baisse nettement.
    return _model().encode(
        [prefix + t for t in texts], normalize_embeddings=True, batch_size=32,
        show_progress_bar=False)


def to_pgvector(vector: np.ndarray) -> str:
    return "[" + ",".join(f"{x:.7f}" for x in vector) + "]"
