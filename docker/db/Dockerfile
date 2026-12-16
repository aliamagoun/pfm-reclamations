# PostgreSQL 16 + pgvector (image de base) + PostGIS (dépôt PGDG déjà configuré)
FROM pgvector/pgvector:pg16
RUN apt-get update \
    && apt-get install -y --no-install-recommends postgresql-16-postgis-3 \
    && rm -rf /var/lib/apt/lists/*
