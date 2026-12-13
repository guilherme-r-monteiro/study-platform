CREATE TABLE speech_file (
    key TEXT PRIMARY KEY,
    path TEXT NOT NULL,
    voice TEXT NOT NULL,
    language TEXT NOT NULL,
    model TEXT NOT NULL,
    seconds REAL NOT NULL,
    made_at TEXT NOT NULL
);
