CREATE TABLE item_flag (
    id TEXT PRIMARY KEY,
    item_id TEXT NOT NULL REFERENCES item (id),
    reason TEXT NOT NULL,
    flagged_at TEXT NOT NULL,
    handled_at TEXT,
    action TEXT CHECK (action IN ('fixed', 'retired', 'kept')),
    note TEXT
);

CREATE INDEX item_flag_item ON item_flag (item_id, handled_at);

ALTER TABLE prepared_session ADD COLUMN pretest_json TEXT NOT NULL DEFAULT '[]';

PRAGMA defer_foreign_keys = ON;

CREATE TEMP TABLE input_saved AS SELECT * FROM input;

DROP TABLE input;

CREATE TABLE input (
    id TEXT PRIMARY KEY,
    session_id TEXT REFERENCES session (id),
    item_id TEXT REFERENCES item (id),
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

INSERT INTO input (id, session_id, item_id, unit_id, kind, context, content_json, variant_json,
    plugin_version, confidence, started_at, seconds)
SELECT id, session_id, item_id, unit_id, kind, context, content_json, variant_json,
    plugin_version, confidence, started_at, seconds FROM input_saved;

DROP TABLE input_saved;

CREATE INDEX input_session_item ON input (session_id, item_id);
CREATE INDEX input_item ON input (item_id);
CREATE INDEX input_unit ON input (unit_id);
