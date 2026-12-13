CREATE TABLE plan_day (
    path_id TEXT NOT NULL,
    computed_at TEXT NOT NULL,
    day TEXT NOT NULL,
    ordinal INTEGER NOT NULL,
    task_kind TEXT NOT NULL CHECK (task_kind IN ('item_review', 'unit_recall', 'new_unit', 'new_items', 'practice_task')),
    ref_id TEXT NOT NULL,
    minutes REAL NOT NULL,
    reason_json TEXT NOT NULL,
    PRIMARY KEY (path_id, day, ordinal)
);
