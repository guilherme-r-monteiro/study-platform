import json
import sqlite3

from pydantic import JsonValue

from organon import clock
from organon.corpus.structure import CorpusParams

PARAM_PREFIX = "corpus."
DEFAULT_INGESTOR_PREFIX = "corpus.default_ingestor."
STORED_FIELDS = ("leaf_min_words", "leaf_max_words", "leaf_min_seconds", "leaf_max_seconds", "numbering_patterns")


def load_params(conn: sqlite3.Connection) -> CorpusParams:
    rows = conn.execute("SELECT key, value_json FROM param WHERE key LIKE 'corpus.%'").fetchall()
    stored = {row["key"]: json.loads(row["value_json"]) for row in rows}
    fields = {name: stored[PARAM_PREFIX + name] for name in STORED_FIELDS if PARAM_PREFIX + name in stored}
    defaults = {
        key.removeprefix(DEFAULT_INGESTOR_PREFIX): value
        for key, value in stored.items()
        if key.startswith(DEFAULT_INGESTOR_PREFIX)
    }
    return CorpusParams.model_validate({**fields, "default_ingestors": defaults})


def save_params(conn: sqlite3.Connection, changes: dict[str, JsonValue]) -> CorpusParams:
    merged = CorpusParams.model_validate({**load_params(conn).model_dump(), **changes})
    at = clock.now().isoformat()
    conn.executemany(
        "INSERT INTO param (key, value_json, changed_at) VALUES (?, ?, ?)"
        " ON CONFLICT (key) DO UPDATE SET value_json = excluded.value_json, changed_at = excluded.changed_at",
        [(PARAM_PREFIX + name, json.dumps(changes[name]), at) for name in STORED_FIELDS if name in changes],
    )
    conn.commit()
    return merged
