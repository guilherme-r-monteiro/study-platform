CREATE TABLE source (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    type TEXT NOT NULL CHECK (type IN ('book', 'pdf', 'web', 'audio', 'video', 'course', 'slides', 'text')),
    language TEXT NOT NULL,
    origin_url TEXT,
    origin_path TEXT,
    entered_at TEXT NOT NULL,
    sha256 TEXT,
    bytes INTEGER,
    raw_path TEXT,
    parent_id TEXT REFERENCES source (id),
    license_note TEXT,
    ingestor TEXT,
    intake_job_id TEXT
);

CREATE UNIQUE INDEX source_sha256 ON source (sha256) WHERE sha256 IS NOT NULL;
CREATE INDEX source_origin_url ON source (origin_url) WHERE origin_url IS NOT NULL;
CREATE INDEX source_parent ON source (parent_id) WHERE parent_id IS NOT NULL;
