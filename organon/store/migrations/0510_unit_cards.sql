CREATE TABLE unit_card (
    id TEXT PRIMARY KEY,
    unit_id TEXT NOT NULL REFERENCES unit (id),
    summary TEXT NOT NULL,
    key_terms_json TEXT NOT NULL,
    prerequisites_json TEXT NOT NULL,
    idea_units_json TEXT NOT NULL,
    author TEXT NOT NULL,
    written_at TEXT NOT NULL
);

CREATE INDEX unit_card_unit ON unit_card (unit_id);

CREATE TABLE citation (
    id TEXT PRIMARY KEY,
    owner_kind TEXT NOT NULL CHECK (owner_kind IN ('card', 'idea_unit', 'item')),
    owner_id TEXT NOT NULL,
    passage_id TEXT NOT NULL REFERENCES passage (id) DEFERRABLE INITIALLY DEFERRED,
    quote TEXT NOT NULL,
    match_position INTEGER NOT NULL
);

CREATE INDEX citation_owner ON citation (owner_kind, owner_id);
CREATE INDEX citation_passage ON citation (passage_id);
