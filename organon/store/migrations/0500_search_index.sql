CREATE VIRTUAL TABLE passage_fts USING fts5(prefix, text, passage_id UNINDEXED, tokenize = 'unicode61 remove_diacritics 2');

CREATE TABLE passage_vector (
    passage_id TEXT PRIMARY KEY REFERENCES passage (id) ON DELETE CASCADE,
    model TEXT NOT NULL,
    model_version TEXT NOT NULL,
    vector BLOB NOT NULL
);
