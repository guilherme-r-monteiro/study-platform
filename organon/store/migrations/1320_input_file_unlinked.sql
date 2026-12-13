CREATE TABLE input_file (
    id TEXT PRIMARY KEY,
    input_id TEXT REFERENCES input (id),
    path TEXT NOT NULL,
    media_type TEXT NOT NULL,
    bytes INTEGER NOT NULL,
    sha256 TEXT NOT NULL,
    uploaded_at TEXT NOT NULL
);

CREATE INDEX input_file_input ON input_file (input_id);

CREATE UNIQUE INDEX grade_agent_once ON grade (input_id) WHERE grader = 'agent';
