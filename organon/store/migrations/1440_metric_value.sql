CREATE TABLE metric_value (
    input_id TEXT NOT NULL REFERENCES input (id),
    metric TEXT NOT NULL,
    value REAL NOT NULL,
    unit TEXT NOT NULL,
    PRIMARY KEY (input_id, metric)
);
