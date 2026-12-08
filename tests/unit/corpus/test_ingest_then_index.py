import sqlite3

import pytest
from pydantic import JsonValue

from organon.corpus import embedding, index
from organon.corpus.index import INDEX_JOB, ingest_then_index

SUBJECT = "s-1"
SOURCE = "src-1"
INGEST_RESULT = {"units": 1}


class RecordingRunner:
    def __init__(self) -> None:
        self.submitted: list[tuple[str, str, JsonValue]] = []

    def submit(self, subject_id: str, kind: str, args: JsonValue) -> str:
        self.submitted.append((subject_id, kind, args))
        return "j-1"


def database(live: bool) -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE unit (id TEXT, source_id TEXT, retired_at TEXT)")
    conn.execute("CREATE TABLE passage (id TEXT, unit_id TEXT)")
    if live:
        conn.execute("INSERT INTO unit VALUES ('u-1', ?, NULL)", (SOURCE,))
        conn.execute("INSERT INTO passage VALUES ('p-1', 'u-1')")
    return conn


def no_embedding(texts: list[str], kind: embedding.EmbedKind) -> list[object]:
    raise AssertionError("the ingest job must not embed")


def fake_ingest(
    conn: sqlite3.Connection, args: JsonValue, report_progress: object
) -> JsonValue:
    return INGEST_RESULT


def test_ingest_returns_and_queues_the_embedding(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(embedding, "embed", no_embedding)
    runner = RecordingRunner()
    args = {"subject_id": SUBJECT, "source_id": SOURCE}
    assert (
        ingest_then_index(
            runner, fake_ingest, database(live=True), args, lambda _: None
        )
        == INGEST_RESULT
    )
    assert runner.submitted == [
        (SUBJECT, INDEX_JOB, {"subject_id": SUBJECT, "source_id": SOURCE})
    ]


def test_no_index_job_without_live_passages() -> None:
    runner = RecordingRunner()
    ingest_then_index(
        runner,
        fake_ingest,
        database(live=False),
        {"subject_id": SUBJECT, "source_id": SOURCE},
        lambda _: None,
    )
    assert runner.submitted == []


def test_after_ingest_hook_is_lexical_only() -> None:
    from organon.corpus.hooks import AFTER_INGEST_HOOKS

    assert index.index_lexical in AFTER_INGEST_HOOKS
    assert index.index_source not in AFTER_INGEST_HOOKS
