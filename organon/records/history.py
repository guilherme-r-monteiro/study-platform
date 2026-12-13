import json
import sqlite3
from datetime import datetime

from pydantic import BaseModel, JsonValue

from organon.engine.input_files import FileRef, files_of_input
from organon.errors import ErrorCode, Invalid


class HistoryGrade(BaseModel):
    grader: str
    score: float
    rating: int
    steps: JsonValue
    criteria: JsonValue
    comment: str | None


class HistoryLink(BaseModel):
    item_id: str | None
    unit_id: str
    source_id: str


class HistoryEntry(BaseModel):
    input_id: str
    item_id: str | None
    unit_id: str
    kind: str
    context: str
    content: dict[str, JsonValue]
    files: list[FileRef]
    at: str
    seconds: float
    confidence: str | None
    grades: list[HistoryGrade]
    source_link: HistoryLink


def _loaded(text: str | None) -> JsonValue:
    return None if text is None else json.loads(text)


def _grades(conn: sqlite3.Connection, input_id: str) -> list[HistoryGrade]:
    rows = conn.execute("SELECT * FROM grade WHERE input_id = ? ORDER BY graded_at, rowid", (input_id,)).fetchall()
    return [
        HistoryGrade(
            grader=row["grader"],
            score=row["score"],
            rating=row["rating"],
            steps=_loaded(row["steps_json"]),
            criteria=_loaded(row["criteria_json"]),
            comment=row["comment"],
        )
        for row in rows
    ]


def history_entry(conn: sqlite3.Connection, subject_id: str, row: sqlite3.Row) -> HistoryEntry:
    return HistoryEntry(
        input_id=row["id"],
        item_id=row["item_id"],
        unit_id=row["unit_id"],
        kind=row["kind"],
        context=row["context"],
        content=json.loads(row["content_json"]),
        files=files_of_input(conn, subject_id, row["id"]),
        at=row["started_at"],
        seconds=row["seconds"],
        confidence=row["confidence"],
        grades=_grades(conn, row["id"]),
        source_link=HistoryLink(item_id=row["item_id"], unit_id=row["unit_id"], source_id=row["source_id"] or ""),
    )


def input_history(
    conn: sqlite3.Connection, subject_id: str, item_id: str | None, unit_id: str | None
) -> list[HistoryEntry]:
    if item_id is None and unit_id is None:
        raise Invalid(ErrorCode.SCHEMA_VIOLATION, "give item_id or unit_id", "item_id")
    rows = conn.execute(
        "SELECT i.*, u.source_id FROM input i LEFT JOIN unit u ON u.id = i.unit_id"
        " WHERE (:item IS NULL OR i.item_id = :item) AND (:unit IS NULL OR i.unit_id = :unit)",
        {"item": item_id, "unit": unit_id},
    ).fetchall()
    ordered = sorted(rows, key=lambda row: (datetime.fromisoformat(row["started_at"]), row["id"]))
    return [history_entry(conn, subject_id, row) for row in ordered]
