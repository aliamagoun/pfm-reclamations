-- Schéma applicatif. Les valeurs autorisées reprennent src/reclamations/schemas.py.

CREATE TABLE complaints (
    id              TEXT PRIMARY KEY,
    channel         TEXT NOT NULL CHECK (channel IN ('formulaire', 'email', 'reseaux_sociaux')),
    language        TEXT CHECK (language IN ('fr', 'ar', 'darija_ar', 'darija_latn')),
    text_masked     TEXT NOT NULL,           -- le texte brut n'est jamais stocké
    commune         TEXT,
    quartier        TEXT,
    geom            geography(Point, 4326),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    status          TEXT NOT NULL DEFAULT 'recue'
                    -- historique : jeu synthétique, considéré comme déjà traité
                    CHECK (status IN ('historique', 'recue', 'en_traitement', 'a_valider',
                                      'validee', 'rejetee', 'erreur')),
    injection_score REAL NOT NULL DEFAULT 0,
    split           TEXT CHECK (split IN ('train', 'val', 'test')),  -- NULL hors jeu synthétique
    is_gold         BOOLEAN NOT NULL DEFAULT FALSE,
    embedding       vector(768)
);
CREATE INDEX complaints_embedding_idx ON complaints USING hnsw (embedding vector_cosine_ops);
CREATE INDEX complaints_geom_idx ON complaints USING gist (geom);
CREATE INDEX complaints_created_idx ON complaints (created_at);
CREATE INDEX complaints_status_idx ON complaints (status);

CREATE TABLE classifications (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    complaint_id    TEXT NOT NULL REFERENCES complaints(id) ON DELETE CASCADE,
    theme           TEXT NOT NULL,
    urgency         TEXT NOT NULL,
    service         TEXT NOT NULL,
    sentiment       TEXT NOT NULL,
    confidence      JSONB NOT NULL DEFAULT '{}',   -- score par champ
    source          TEXT NOT NULL
                    CHECK (source IN ('reference', 'llm', 'classifier', 'hybrid', 'human')),
    model           TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX classifications_complaint_idx ON classifications (complaint_id, created_at DESC);

CREATE TABLE complaint_links (
    complaint_id    TEXT NOT NULL REFERENCES complaints(id) ON DELETE CASCADE,
    duplicate_of    TEXT NOT NULL REFERENCES complaints(id) ON DELETE CASCADE,
    similarity      REAL NOT NULL,
    distance_m      REAL,
    delta_h         REAL,
    PRIMARY KEY (complaint_id, duplicate_of),
    CHECK (complaint_id <> duplicate_of)
);

CREATE TABLE signals (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    commune         TEXT NOT NULL,
    theme           TEXT NOT NULL,
    day             DATE NOT NULL,
    count           INTEGER NOT NULL,
    baseline        REAL NOT NULL,
    score           REAL NOT NULL,
    UNIQUE (commune, theme, day)
);

CREATE TABLE regulations (
    article         TEXT PRIMARY KEY,        -- ex. DEC-3
    doc             TEXT NOT NULL,
    title           TEXT NOT NULL,
    content         TEXT NOT NULL,
    embedding       vector(768)
);
CREATE INDEX regulations_embedding_idx ON regulations USING hnsw (embedding vector_cosine_ops);

CREATE TABLE drafts (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    complaint_id    TEXT NOT NULL REFERENCES complaints(id) ON DELETE CASCADE,
    version         INTEGER NOT NULL DEFAULT 1,
    language        TEXT NOT NULL,
    body            TEXT NOT NULL,
    citations       JSONB NOT NULL DEFAULT '[]',
    model           TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (complaint_id, version)
);

CREATE TABLE reviews (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    complaint_id    TEXT NOT NULL REFERENCES complaints(id) ON DELETE CASCADE,
    draft_id        BIGINT REFERENCES drafts(id),  -- NULL si injection suspectée (pas de brouillon)
    action          TEXT NOT NULL CHECK (action IN ('accept', 'edit', 'reject')),
    final_body      TEXT,
    reason          TEXT,
    duration_s      REAL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE corrections (
    id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    complaint_id    TEXT NOT NULL REFERENCES complaints(id) ON DELETE CASCADE,
    field           TEXT NOT NULL CHECK (field IN ('theme', 'urgency', 'service', 'sentiment')),
    predicted       TEXT NOT NULL,
    corrected       TEXT NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Pas de clé étrangère : la trace doit survivre à la suppression d'un dossier.
CREATE TABLE audit_log (
    seq             BIGINT PRIMARY KEY,
    ts              TIMESTAMPTZ NOT NULL,
    complaint_id    TEXT,
    actor           TEXT NOT NULL,
    action          TEXT NOT NULL,
    rule_codes      JSONB NOT NULL DEFAULT '[]',
    payload         JSONB NOT NULL DEFAULT '{}',
    prev_hash       CHAR(64) NOT NULL,
    hash            CHAR(64) NOT NULL UNIQUE
);
CREATE INDEX audit_complaint_idx ON audit_log (complaint_id);
