CREATE TABLE path_version (
    path_id TEXT NOT NULL,
    version INTEGER NOT NULL,
    document_json TEXT NOT NULL,
    submitted_at TEXT NOT NULL,
    PRIMARY KEY (path_id, version)
);

CREATE TABLE path_unit (
    path_id TEXT NOT NULL,
    version INTEGER NOT NULL,
    ordinal INTEGER NOT NULL,
    unit_id TEXT NOT NULL REFERENCES unit (id),
    PRIMARY KEY (path_id, version, ordinal)
);

CREATE TABLE path_group (
    path_id TEXT NOT NULL,
    version INTEGER NOT NULL,
    group_id TEXT NOT NULL,
    kind TEXT NOT NULL CHECK (kind IN ('confusable', 'skill')),
    member_kind TEXT NOT NULL CHECK (member_kind IN ('unit', 'item')),
    member_id TEXT NOT NULL
);

CREATE INDEX path_group_path ON path_group (path_id, version);

CREATE TABLE time_target (
    path_id TEXT NOT NULL,
    weekday INTEGER NOT NULL CHECK (weekday BETWEEN 0 AND 6),
    minutes INTEGER NOT NULL CHECK (minutes BETWEEN 0 AND 1440),
    valid_from TEXT NOT NULL,
    PRIMARY KEY (path_id, weekday, valid_from)
);
