-- Schéma ETICS — contrats bancaires (SQLite)
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS documents (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    filename      TEXT NOT NULL UNIQUE,
    doc_type      TEXT,                 -- convention de compte, crédit, tarifs...
    bank_name     TEXT,
    language      TEXT CHECK (language IN ('fr', 'en', 'ar')) DEFAULT 'fr',
    nb_pages      INTEGER,
    risk_score    REAL,                 -- 0 (sain) à 100 (très toxique)
    is_toxic      INTEGER,              -- 0/1
    analysed_at   TEXT,
    model_used    TEXT
);

CREATE TABLE IF NOT EXISTS clauses (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    document_id   INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    clause_ref    TEXT,                 -- ex. "Article 20"
    page_number   INTEGER,
    text          TEXT NOT NULL,
    embedding     TEXT                  -- JSON (liste de floats) ; pgvector plus tard
);

CREATE TABLE IF NOT EXISTS categories (
    id            INTEGER PRIMARY KEY,
    code          TEXT NOT NULL UNIQUE,
    name          TEXT NOT NULL,
    description   TEXT
);

CREATE TABLE IF NOT EXISTS findings (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    clause_id         INTEGER NOT NULL REFERENCES clauses(id) ON DELETE CASCADE,
    category_id       INTEGER NOT NULL REFERENCES categories(id),
    explanation       TEXT NOT NULL,
    excerpt           TEXT,             -- passage exact qui pose problème
    severity          TEXT CHECK (severity IN ('low', 'med', 'high')),
    score_of_toxicity REAL CHECK (score_of_toxicity BETWEEN 0 AND 1),
    recommendation    TEXT              -- reformulation plus équitable
);

CREATE TABLE IF NOT EXISTS chat_sessions (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    user_uid      TEXT,
    document_id   INTEGER REFERENCES documents(id) ON DELETE SET NULL,
    question      TEXT NOT NULL,
    response      TEXT,
    created_at    TEXT DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_clauses_doc ON clauses(document_id);
CREATE INDEX IF NOT EXISTS idx_findings_clause ON findings(clause_id);
