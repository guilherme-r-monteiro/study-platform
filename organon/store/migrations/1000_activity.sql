CREATE TABLE activity (
    id INTEGER PRIMARY KEY,
    session_id TEXT NOT NULL REFERENCES session (id),
    at TEXT NOT NULL,
    kind TEXT NOT NULL CHECK (kind IN ('input', 'scroll', 'playback', 'frame', 'visible'))
);

CREATE INDEX activity_session_at ON activity (session_id, at);

INSERT INTO param (key, value_json, changed_at) VALUES ('time.idle_seconds', '120', '1970-01-01T00:00:00+00:00');
