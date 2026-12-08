CREATE TABLE item_schedule (
    item_id TEXT PRIMARY KEY REFERENCES item (id),
    fsrs_json TEXT NOT NULL,
    due TEXT NOT NULL,
    stability REAL,
    difficulty REAL,
    reps INTEGER NOT NULL,
    lapses INTEGER NOT NULL,
    last_review TEXT
);

CREATE TABLE prepared_session (
    id TEXT PRIMARY KEY,
    path_id TEXT NOT NULL REFERENCES path (id),
    day TEXT NOT NULL,
    device TEXT NOT NULL CHECK (device IN ('phone', 'computer')),
    built_at TEXT NOT NULL,
    items_json TEXT NOT NULL,
    state TEXT NOT NULL CHECK (state IN ('ready', 'started', 'stale')),
    UNIQUE (path_id, day, device)
);

CREATE TABLE session (
    id TEXT PRIMARY KEY,
    path_id TEXT NOT NULL REFERENCES path (id),
    prepared_id TEXT REFERENCES prepared_session (id),
    device TEXT NOT NULL CHECK (device IN ('phone', 'computer')),
    started_at TEXT NOT NULL,
    ended_at TEXT,
    active_seconds REAL NOT NULL DEFAULT 0,
    queue_json TEXT NOT NULL
);

CREATE INDEX session_prepared ON session (prepared_id);

CREATE TABLE input (
    id TEXT PRIMARY KEY,
    session_id TEXT REFERENCES session (id),
    item_id TEXT NOT NULL REFERENCES item (id),
    unit_id TEXT NOT NULL,
    kind TEXT NOT NULL,
    context TEXT NOT NULL CHECK (context IN ('review', 'test', 'pretest', 'practice')),
    content_json TEXT NOT NULL,
    variant_json TEXT,
    plugin_version TEXT,
    confidence TEXT CHECK (confidence IN ('sure', 'not_sure')),
    started_at TEXT NOT NULL,
    seconds REAL NOT NULL
);

CREATE INDEX input_session_item ON input (session_id, item_id);
CREATE INDEX input_item ON input (item_id);

CREATE TABLE grade (
    id TEXT PRIMARY KEY,
    input_id TEXT NOT NULL REFERENCES input (id),
    grader TEXT NOT NULL CHECK (grader IN ('rule', 'plugin', 'self', 'agent')),
    score REAL NOT NULL,
    rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 4),
    steps_json TEXT,
    criteria_json TEXT,
    feedback TEXT NOT NULL,
    comment TEXT,
    graded_at TEXT NOT NULL
);

CREATE INDEX grade_input ON grade (input_id);
