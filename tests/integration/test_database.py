"""Vérifie que la base démarrée par Docker Compose est complète."""

import pytest

from reclamations.db import connect

pytestmark = pytest.mark.db

TABLES = {"complaints", "classifications", "complaint_links", "signals", "regulations",
          "drafts", "reviews", "corrections", "audit_log"}


def test_extensions_tables_and_indexes():
    with connect() as conn:
        extensions = {r["extname"] for r in conn.execute("SELECT extname FROM pg_extension")}
        tables = {r["tablename"] for r in conn.execute(
            "SELECT tablename FROM pg_tables WHERE schemaname = 'public'")}
        indexes = " ".join(r["indexdef"] for r in conn.execute(
            "SELECT indexdef FROM pg_indexes WHERE schemaname = 'public'"))
    assert {"postgis", "vector"} <= extensions
    assert TABLES <= tables
    assert "USING hnsw (embedding vector_cosine_ops)" in indexes
    assert "USING gist (geom)" in indexes


def test_vector_and_geography_queries():
    with connect() as conn:
        row = conn.execute(
            """SELECT '[1,0]'::vector <=> '[0,1]'::vector AS cosine,
                      ST_Distance('POINT(-6.3498 32.3373)'::geography,
                                  'POINT(-6.3620 32.3460)'::geography) AS meters"""
        ).fetchone()
    assert row["cosine"] == pytest.approx(1)
    assert 1000 < row["meters"] < 2000
