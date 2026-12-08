CREATE TABLE media_position (
    unit_id TEXT PRIMARY KEY REFERENCES unit (id),
    position_s REAL NOT NULL,
    saved_at TEXT NOT NULL
);
