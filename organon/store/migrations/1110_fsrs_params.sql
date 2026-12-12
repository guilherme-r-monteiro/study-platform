CREATE TABLE fsrs_params (
    id INTEGER PRIMARY KEY,
    params_json TEXT NOT NULL,
    fitted_at TEXT NOT NULL,
    review_count INTEGER NOT NULL
);

INSERT OR IGNORE INTO param (key, value_json, changed_at) VALUES
    ('fsrs.min_reviews', '1000', '1970-01-01T00:00:00+00:00'),
    ('fsrs.refit_days', '30', '1970-01-01T00:00:00+00:00');
