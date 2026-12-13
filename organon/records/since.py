import sqlite3
from datetime import datetime

from pydantic import BaseModel

from organon.items.flags import Flag, FlagState, flags_in_state
from organon.records.history import HistoryEntry
from organon.records.input_pages import input_page


class PathChange(BaseModel):
    version: int
    submitted_at: str


class ItemChange(BaseModel):
    item_id: str
    version: int
    status: str
    at: str


class RecordsSince(BaseModel):
    inputs: list[HistoryEntry]
    flags: list[Flag]
    path_changes: list[PathChange]
    item_changes: list[ItemChange]
    next_cursor: str | None


def _later(text: str | None, since: datetime) -> bool:
    return text is not None and datetime.fromisoformat(text) > since


def _flags_after(conn: sqlite3.Connection, path_id: str, since: datetime) -> list[Flag]:
    every = [entry for state in FlagState for entry in flags_in_state(conn, path_id, state)]
    touched = [entry for entry in every if _later(entry.flagged_at, since) or _later(entry.handled_at, since)]
    return sorted(touched, key=lambda entry: (entry.flagged_at, entry.flag_id))


def _path_changes(conn: sqlite3.Connection, path_id: str, since: datetime) -> list[PathChange]:
    rows = conn.execute(
        "SELECT version, submitted_at FROM path_version WHERE path_id = ? ORDER BY version", (path_id,)
    ).fetchall()
    return [PathChange(version=row["version"], submitted_at=row["submitted_at"]) for row in rows
            if _later(row["submitted_at"], since)]


def _item_changes(conn: sqlite3.Connection, path_id: str, since: datetime) -> list[ItemChange]:
    rows = conn.execute(
        "SELECT id, version, status, created_at FROM item WHERE path_id = ? ORDER BY created_at, id", (path_id,)
    ).fetchall()
    return [ItemChange(item_id=row["id"], version=row["version"], status=row["status"], at=row["created_at"])
            for row in rows if _later(row["created_at"], since)]


def records_since(
    conn: sqlite3.Connection, subject_id: str, path_id: str, since: datetime, limit: int, cursor: str | None
) -> RecordsSince:
    page = input_page(conn, subject_id, path_id, since, limit, cursor)
    first_page = cursor is None
    return RecordsSince(
        inputs=page.inputs,
        flags=_flags_after(conn, path_id, since) if first_page else [],
        path_changes=_path_changes(conn, path_id, since) if first_page else [],
        item_changes=_item_changes(conn, path_id, since) if first_page else [],
        next_cursor=page.next_cursor,
    )
