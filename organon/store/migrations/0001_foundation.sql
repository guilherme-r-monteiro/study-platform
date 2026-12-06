CREATE TABLE IF NOT EXISTS organon_migration (
    name TEXT PRIMARY KEY,
    applied_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS migration_audit (
    id INTEGER PRIMARY KEY,
    migration TEXT,
    table_name TEXT,
    rows_before INTEGER,
    rows_after INTEGER,
    at TEXT
);

CREATE TABLE job (
    id TEXT PRIMARY KEY,
    kind TEXT NOT NULL,
    args_json TEXT NOT NULL,
    state TEXT NOT NULL CHECK (state IN ('queued', 'running', 'done', 'failed')),
    progress REAL NOT NULL DEFAULT 0,
    result_json TEXT,
    error_json TEXT,
    created_at TEXT NOT NULL,
    ended_at TEXT
);

CREATE INDEX job_state ON job (state);

CREATE TABLE param (
    key TEXT PRIMARY KEY,
    value_json TEXT NOT NULL,
    changed_at TEXT NOT NULL
);
