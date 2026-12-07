CREATE TABLE unit (
    id TEXT PRIMARY KEY,
    source_id TEXT NOT NULL REFERENCES source (id),
    parent_id TEXT REFERENCES unit (id),
    ordinal INTEGER NOT NULL,
    title TEXT NOT NULL,
    structure_origin TEXT NOT NULL CHECK (structure_origin IN ('toc', 'heading', 'media_chapter', 'topic_cut', 'page_range', 'manual')),
    locator_start_json TEXT NOT NULL,
    locator_end_json TEXT NOT NULL,
    words INTEGER NOT NULL,
    seconds REAL,
    is_leaf INTEGER NOT NULL CHECK (is_leaf IN (0, 1)),
    retired_at TEXT
);

CREATE INDEX unit_source ON unit (source_id);
CREATE INDEX unit_parent ON unit (parent_id);

CREATE TABLE unit_edit (
    id TEXT PRIMARY KEY,
    source_id TEXT NOT NULL,
    op TEXT NOT NULL CHECK (op IN ('split', 'merge', 'rename', 'move')),
    args_json TEXT NOT NULL,
    reason TEXT NOT NULL,
    author TEXT NOT NULL,
    at TEXT NOT NULL
);

CREATE INDEX unit_edit_source ON unit_edit (source_id);

CREATE TABLE unit_id_map (
    old_id TEXT NOT NULL,
    new_id TEXT NOT NULL,
    edit_id TEXT,
    PRIMARY KEY (old_id, new_id)
);

CREATE TABLE passage (
    id TEXT PRIMARY KEY,
    unit_id TEXT NOT NULL REFERENCES unit (id),
    ordinal INTEGER NOT NULL,
    text TEXT NOT NULL,
    locator_json TEXT NOT NULL,
    ocr INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX passage_unit ON passage (unit_id);

CREATE TABLE figure (
    id TEXT PRIMARY KEY,
    unit_id TEXT NOT NULL REFERENCES unit (id),
    file_path TEXT NOT NULL,
    page INTEGER,
    region_json TEXT,
    caption TEXT
);

CREATE INDEX figure_unit ON figure (unit_id);

CREATE TABLE ingest_run (
    id TEXT PRIMARY KEY,
    source_id TEXT NOT NULL REFERENCES source (id),
    ingestor TEXT,
    ingestor_version TEXT,
    started_at TEXT NOT NULL,
    ended_at TEXT,
    state TEXT NOT NULL CHECK (state IN ('done', 'failed')),
    report_json TEXT NOT NULL,
    detected_json TEXT
);

CREATE INDEX ingest_run_source ON ingest_run (source_id);
