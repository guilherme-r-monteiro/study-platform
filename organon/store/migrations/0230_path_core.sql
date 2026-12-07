CREATE TABLE path (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    goal TEXT,
    deadline TEXT,
    desired_retention REAL NOT NULL DEFAULT 0.90,
    voice TEXT,
    voice_language TEXT,
    current_version INTEGER
);

CREATE TABLE path_plugin (
    path_id TEXT NOT NULL REFERENCES path (id),
    plugin_id TEXT NOT NULL,
    major INTEGER NOT NULL,
    enabled_at TEXT NOT NULL,
    disabled_at TEXT
);

CREATE INDEX path_plugin_path ON path_plugin (path_id);
