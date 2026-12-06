import sqlite3

from pydantic import JsonValue

NO_INGESTOR_RESULT: dict[str, JsonValue] = {"ingested": False, "reason": "no ingestor"}


def ingest_source(conn: sqlite3.Connection, source_id: str, ingestor: str | None) -> dict[str, JsonValue]:
    return dict(NO_INGESTOR_RESULT)
