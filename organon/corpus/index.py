import logging
import sqlite3
from collections.abc import Callable

import numpy as np
from pydantic import BaseModel, JsonValue

from organon.corpus import embedding
from organon.corpus.hooks import register_after_ingest
from organon.corpus.reader import unit_path
from organon.corpus.unit_store import require_source
from organon.errors import ErrorCode, OrganonError
from organon.jobs.runner import JobHandler, JobRunner, ProgressReporter
from organon.settings import Settings

INDEX_JOB = "index"
PATH_SEPARATOR = " › "
VECTOR_BYTE_ORDER = "<f4"

LOGGER = logging.getLogger(__name__)

LIVE_PASSAGES_SQL = """
SELECT p.id, p.text, p.unit_id FROM passage p JOIN unit u ON u.id = p.unit_id
WHERE u.retired_at IS NULL AND u.source_id = ? ORDER BY u.rowid, p.ordinal
"""

STALE_VECTORS_SQL = """
SELECT p.id, u.source_id FROM passage p JOIN unit u ON u.id = p.unit_id
LEFT JOIN passage_vector v ON v.passage_id = p.id
WHERE u.retired_at IS NULL AND (v.passage_id IS NULL OR v.model != ? OR v.model_version != ?)
"""

HAS_LIVE_PASSAGES_SQL = """
SELECT 1 FROM passage p JOIN unit u ON u.id = p.unit_id WHERE u.retired_at IS NULL AND u.source_id = ? LIMIT 1
"""

VECTOR_UPSERT = """
INSERT INTO passage_vector (passage_id, model, model_version, vector) VALUES (?, ?, ?, ?)
ON CONFLICT (passage_id) DO UPDATE SET model = excluded.model, model_version = excluded.model_version,
  vector = excluded.vector
"""


class IndexJobArgs(BaseModel):
    subject_id: str
    source_id: str | None = None


class IndexEntry(BaseModel):
    passage_id: str
    prefix: str
    text: str

    @property
    def indexed(self) -> str:
        return f"{self.prefix}{PATH_SEPARATOR}{self.text}"


def index_text(source_title: str, unit_path: list[str], passage_text: str) -> str:
    return PATH_SEPARATOR.join([source_title, *unit_path, passage_text])


def vector_blob(vector: np.ndarray) -> bytes:
    return np.asarray(vector, dtype=VECTOR_BYTE_ORDER).tobytes()


def blob_vector(blob: bytes) -> np.ndarray:
    return np.frombuffer(blob, dtype=VECTOR_BYTE_ORDER).astype(np.float32)


def _unit_paths(conn: sqlite3.Connection, source_id: str) -> dict[str, list[str]]:
    units = conn.execute("SELECT * FROM unit WHERE source_id = ? AND retired_at IS NULL", (source_id,)).fetchall()
    return {unit["id"]: unit_path(conn, unit) for unit in units}


def _entries(conn: sqlite3.Connection, source_id: str) -> list[IndexEntry]:
    title = require_source(conn, source_id)["title"]
    paths = _unit_paths(conn, source_id)
    return [
        IndexEntry(
            passage_id=row["id"],
            prefix=PATH_SEPARATOR.join([title, *paths[row["unit_id"]]]),
            text=row["text"],
        )
        for row in conn.execute(LIVE_PASSAGES_SQL, (source_id,)).fetchall()
    ]


def _passage_vectors(entries: list[IndexEntry]) -> list[np.ndarray]:
    return embedding.embed([entry.indexed for entry in entries], "passage")


def _write_vectors(conn: sqlite3.Connection, entries: list[IndexEntry], vectors: list[np.ndarray]) -> int:
    conn.executemany(
        VECTOR_UPSERT,
        [
            (entry.passage_id, embedding.EMBEDDING_MODEL, embedding.EMBEDDING_MODEL_VERSION, vector_blob(vector))
            for entry, vector in zip(entries, vectors, strict=True)
        ],
    )
    return len(entries)


def _replace_fts(conn: sqlite3.Connection, source_id: str, entries: list[IndexEntry]) -> None:
    conn.execute(
        "DELETE FROM passage_fts WHERE passage_id NOT IN (SELECT id FROM passage)"
        " OR passage_id IN (SELECT p.id FROM passage p JOIN unit u ON u.id = p.unit_id WHERE u.source_id = ?)",
        (source_id,),
    )
    conn.executemany(
        "INSERT INTO passage_fts (prefix, text, passage_id) VALUES (?, ?, ?)",
        [(entry.prefix, entry.text, entry.passage_id) for entry in entries],
    )


def _vectors_if_installed(source_id: str, entries: list[IndexEntry]) -> list[np.ndarray]:
    try:
        return _passage_vectors(entries)
    except OrganonError as error:
        if error.code != ErrorCode.MODEL_NOT_INSTALLED:
            raise
        LOGGER.warning(
            "lexical index only: the embedding model is not installed",
            extra={"source_id": source_id, "model": embedding.EMBEDDING_MODEL, "code": error.code},
        )
        return []


def index_source(conn: sqlite3.Connection, source_id: str) -> int:
    entries = _entries(conn, source_id)
    vectors = _vectors_if_installed(source_id, entries)
    try:
        _replace_fts(conn, source_id, entries)
        conn.execute(
            "DELETE FROM passage_vector WHERE passage_id IN"
            " (SELECT p.id FROM passage p JOIN unit u ON u.id = p.unit_id WHERE u.source_id = ?)",
            (source_id,),
        )
        if vectors:
            _write_vectors(conn, entries, vectors)
    except sqlite3.Error:
        conn.rollback()
        raise
    conn.commit()
    return len(entries)


def saved_vectors(conn: sqlite3.Connection, source_id: str) -> list[tuple[str, str, str, bytes]]:
    rows = conn.execute(
        "SELECT v.passage_id, v.model, v.model_version, v.vector FROM passage_vector v"
        " JOIN passage p ON p.id = v.passage_id JOIN unit u ON u.id = p.unit_id WHERE u.source_id = ?",
        (source_id,),
    ).fetchall()
    return [(row[0], row[1], row[2], row[3]) for row in rows]


def refresh_after_edit(conn: sqlite3.Connection, source_id: str, saved: list[tuple[str, str, str, bytes]]) -> int:
    conn.executemany(
        "INSERT OR IGNORE INTO passage_vector (passage_id, model, model_version, vector)"
        " SELECT ?, ?, ?, ? WHERE EXISTS (SELECT 1 FROM passage WHERE id = ?)",
        [(*row, row[0]) for row in saved],
    )
    entries = _entries(conn, source_id)
    _replace_fts(conn, source_id, entries)
    conn.commit()
    current = {
        row[0]
        for row in conn.execute(
            "SELECT passage_id FROM passage_vector WHERE model = ? AND model_version = ?",
            (embedding.EMBEDDING_MODEL, embedding.EMBEDDING_MODEL_VERSION),
        )
    }
    missing = [entry for entry in entries if entry.passage_id not in current]
    vectors = _vectors_if_installed(source_id, missing)
    count = _write_vectors(conn, missing, vectors) if vectors else 0
    conn.commit()
    return count


def rebuild_vectors(conn: sqlite3.Connection) -> int:
    stale = conn.execute(
        STALE_VECTORS_SQL, (embedding.EMBEDDING_MODEL, embedding.EMBEDDING_MODEL_VERSION)
    ).fetchall()
    stale_ids = {row["id"] for row in stale}
    entries = [
        entry
        for source_id in sorted({row["source_id"] for row in stale})
        for entry in _entries(conn, source_id)
        if entry.passage_id in stale_ids
    ]
    count = _write_vectors(conn, entries, _passage_vectors(entries))
    conn.commit()
    return count


def rebuild_index(conn: sqlite3.Connection) -> int:
    for row in conn.execute("SELECT id FROM source ORDER BY rowid").fetchall():
        _replace_fts(conn, row["id"], _entries(conn, row["id"]))
    conn.commit()
    return rebuild_vectors(conn)


def index_job(
    settings: Settings,
    conn: sqlite3.Connection,
    args: JsonValue,
    report_progress: Callable[[float], None],
) -> JsonValue:
    job_args = IndexJobArgs.model_validate(args)
    if job_args.source_id is not None:
        return {"vectors": index_source(conn, job_args.source_id)}
    return {"vectors": rebuild_index(conn)}


def index_lexical(conn: sqlite3.Connection, source_id: str) -> None:
    _replace_fts(conn, source_id, _entries(conn, source_id))
    conn.commit()


def ingest_then_index(
    runner: JobRunner, ingest: JobHandler, conn: sqlite3.Connection, args: JsonValue, report_progress: ProgressReporter
) -> JsonValue:
    result = ingest(conn, args, report_progress)
    target = IndexJobArgs.model_validate(args)
    if conn.execute(HAS_LIVE_PASSAGES_SQL, (target.source_id,)).fetchone():
        runner.submit(target.subject_id, INDEX_JOB, target.model_dump())
    return result


register_after_ingest(index_lexical)
