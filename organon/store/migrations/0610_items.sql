CREATE TABLE item (
    id TEXT PRIMARY KEY,
    path_id TEXT NOT NULL REFERENCES path (id),
    unit_id TEXT NOT NULL REFERENCES unit (id),
    type_id TEXT NOT NULL,
    type_major INTEGER NOT NULL,
    body_json TEXT NOT NULL,
    answer_json TEXT NOT NULL,
    rubric_json TEXT,
    media_json TEXT NOT NULL,
    origin TEXT NOT NULL CHECK (origin IN ('agent', 'learner', 'imported')),
    version INTEGER NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('active', 'retired')),
    created_at TEXT NOT NULL,
    retired_reason TEXT
);

CREATE INDEX item_path ON item (path_id, status);

CREATE TABLE item_version (
    item_id TEXT NOT NULL REFERENCES item (id),
    version INTEGER NOT NULL,
    body_json TEXT NOT NULL,
    answer_json TEXT NOT NULL,
    rubric_json TEXT,
    media_json TEXT NOT NULL,
    citations_json TEXT NOT NULL,
    reason TEXT NOT NULL,
    replaced_at TEXT NOT NULL,
    PRIMARY KEY (item_id, version)
);

CREATE TABLE narration (
    id TEXT PRIMARY KEY,
    item_id TEXT UNIQUE REFERENCES item (id),
    unit_id TEXT UNIQUE REFERENCES unit (id),
    text TEXT NOT NULL,
    speech_key TEXT,
    CHECK ((item_id IS NULL) <> (unit_id IS NULL))
);
