CREATE TABLE unit_schedule (
    path_id TEXT NOT NULL,
    unit_id TEXT NOT NULL,
    fsrs_json TEXT NOT NULL,
    due TEXT NOT NULL,
    last_recall TEXT,
    PRIMARY KEY (path_id, unit_id)
);

CREATE TABLE recall (
    id TEXT PRIMARY KEY,
    path_id TEXT NOT NULL,
    unit_id TEXT NOT NULL,
    mode TEXT NOT NULL CHECK (mode IN ('spoken', 'written')),
    started_at TEXT NOT NULL,
    audio_path TEXT,
    transcript_state TEXT NOT NULL DEFAULT 'none' CHECK (transcript_state IN ('none', 'queued', 'running', 'done', 'failed')),
    transcript TEXT,
    idea_units_json TEXT NOT NULL,
    input_id TEXT
);

CREATE INDEX recall_unit ON recall (unit_id);

INSERT OR IGNORE INTO param (key, value_json, changed_at) VALUES
    ('unit_recall.enabled', 'false', strftime('%Y-%m-%dT%H:%M:%S+00:00', 'now')),
    ('unit_recall.started_at', 'null', strftime('%Y-%m-%dT%H:%M:%S+00:00', 'now')),
    ('unit_recall.rating_thresholds', '[0.5, 0.75, 0.9]', strftime('%Y-%m-%dT%H:%M:%S+00:00', 'now'));

CREATE VIEW pa_cycle_event AS
SELECT id, topico AS topic, data AS day, recall FROM giro_evento WHERE recall IS NOT NULL;

CREATE VIEW pa_topic_unit AS
SELECT topico AS topic, 'bs:' || secao AS unit_id FROM topico_secao;
