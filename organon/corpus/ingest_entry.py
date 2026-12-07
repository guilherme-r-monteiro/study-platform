import sqlite3

from pydantic import JsonValue

from organon.corpus.pipeline import database_folder, run_ingest
from organon.errors import ErrorCode, Invalid

NO_INGESTOR_RESULT: dict[str, JsonValue] = {"ingested": False, "reason": "no ingestor"}


def ingest_source(conn: sqlite3.Connection, source_id: str, ingestor: str | None) -> dict[str, JsonValue]:
    try:
        result = run_ingest(conn, database_folder(conn), source_id, ingestor)
    except Invalid as error:
        if error.code != ErrorCode.NO_INGESTOR_FOR_TYPE:
            raise
        return dict(NO_INGESTOR_RESULT)
    return {"ingested": True, **result.model_dump()}
