"""Accès à PostgreSQL (synchrone, pour éviter les soucis de boucle d'événements sous Windows)."""

import psycopg
from psycopg.rows import dict_row

from reclamations.config import get_settings


def connect(**kwargs) -> psycopg.Connection:
    """Ouvre une connexion ; à utiliser avec `with` (validation ou annulation automatique)."""
    return psycopg.connect(get_settings().database_dsn, row_factory=dict_row, **kwargs)
