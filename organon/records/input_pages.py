import sqlite3
from datetime import datetime

from pydantic import BaseModel

from organon.records import cursor as page_cursor
from organon.records.history import HistoryEntry, history_entry

PATH_INPUTS_SQL = """
SELECT i.*, u.source_id FROM input i LEFT JOIN unit u ON u.id = i.unit_id
WHERE i.item_id IN (SELECT id FROM item WHERE path_id = :path)
   OR (i.item_id IS NULL AND i.unit_id IN
       (SELECT pu.unit_id FROM path_unit pu JOIN path p ON p.id = pu.path_id AND p.current_version = pu.version
        WHERE p.id = :path))
"""


class InputPage(BaseModel):
    inputs: list[HistoryEntry]
    next_cursor: str | None


def _order_key(row: sqlite3.Row) -> tuple[datetime, str]:
    return datetime.fromisoformat(row["started_at"]), row["id"]


def _after(rows: list[sqlite3.Row], since: datetime | None, cursor: str | None) -> list[sqlite3.Row]:
    kept = [row for row in rows if since is None or _order_key(row)[0] > since]
    if cursor is None:
        return kept
    at, row_id = page_cursor.decode(cursor)
    last = (datetime.fromisoformat(at), row_id)
    return [row for row in kept if _order_key(row) > last]


def input_page(
    conn: sqlite3.Connection, subject_id: str, path_id: str, since: datetime | None, limit: int, cursor: str | None
) -> InputPage:
    rows = sorted(conn.execute(PATH_INPUTS_SQL, {"path": path_id}).fetchall(), key=_order_key)
    remaining = _after(rows, since, cursor)
    page = remaining[:limit]
    last = page[-1] if len(remaining) > limit else None
    return InputPage(
        inputs=[history_entry(conn, subject_id, row) for row in page],
        next_cursor=page_cursor.encode(last["started_at"], last["id"]) if last else None,
    )
