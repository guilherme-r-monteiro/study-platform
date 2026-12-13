import secrets
import sqlite3
from enum import StrEnum

from pydantic import BaseModel

from organon import clock
from organon.engine.prebuild import queue_prebuild
from organon.errors import Conflict, ErrorCode, NotFound
from organon.items.bank import retire_item

FLAG_ID_PREFIX = "f-"
ID_BYTES = 6


class FlagAction(StrEnum):
    FIXED = "fixed"
    RETIRED = "retired"
    KEPT = "kept"


class FlagState(StrEnum):
    OPEN = "open"
    HANDLED = "handled"


class Flag(BaseModel):
    flag_id: str
    item_id: str
    reason: str
    flagged_at: str
    handled_at: str | None
    action: FlagAction | None
    note: str | None


STATE_FILTER = {FlagState.OPEN: "f.handled_at IS NULL", FlagState.HANDLED: "f.handled_at IS NOT NULL"}


def _flag(row: sqlite3.Row) -> Flag:
    return Flag(
        flag_id=row["id"],
        item_id=row["item_id"],
        reason=row["reason"],
        flagged_at=row["flagged_at"],
        handled_at=row["handled_at"],
        action=row["action"],
        note=row["note"],
    )


def _item_path(conn: sqlite3.Connection, item_id: str) -> str:
    row = conn.execute("SELECT path_id FROM item WHERE id = ?", (item_id,)).fetchone()
    if row is None:
        raise NotFound(ErrorCode.UNKNOWN_ITEM, f"no item {item_id}", "item_id")
    return row["path_id"]


def _require_flag(conn: sqlite3.Connection, flag_id: str) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM item_flag WHERE id = ?", (flag_id,)).fetchone()
    if row is None:
        raise NotFound(ErrorCode.UNKNOWN_FLAG, f"no flag {flag_id}", "flag_id")
    return row


def flag(conn: sqlite3.Connection, item_id: str, reason: str) -> str:
    path_id = _item_path(conn, item_id)
    flag_id = FLAG_ID_PREFIX + secrets.token_hex(ID_BYTES)
    conn.execute(
        "INSERT INTO item_flag (id, item_id, reason, flagged_at) VALUES (?, ?, ?, ?)",
        (flag_id, item_id, reason, clock.now().isoformat()),
    )
    queue_prebuild(conn, path_id)
    return flag_id


def flags_in_state(conn: sqlite3.Connection, path_id: str, state: FlagState) -> list[Flag]:
    rows = conn.execute(
        "SELECT f.* FROM item_flag f JOIN item i ON i.id = f.item_id WHERE i.path_id = ? AND "
        + STATE_FILTER[state]
        + " ORDER BY f.flagged_at, f.rowid",
        (path_id,),
    ).fetchall()
    return [_flag(row) for row in rows]


def open_flags(conn: sqlite3.Connection, path_id: str) -> list[Flag]:
    return flags_in_state(conn, path_id, FlagState.OPEN)


def handle(conn: sqlite3.Connection, flag_id: str, action: FlagAction, note: str) -> Flag:
    row = _require_flag(conn, flag_id)
    if row["handled_at"] is not None:
        raise Conflict(ErrorCode.FLAG_ALREADY_HANDLED, f"flag {flag_id} is handled", "flag_id")
    conn.execute(
        "UPDATE item_flag SET handled_at = ?, action = ?, note = ? WHERE id = ?",
        (clock.now().isoformat(), action, note, flag_id),
    )
    if action == FlagAction.RETIRED:
        retire_item(conn, row["item_id"], note)
    else:
        queue_prebuild(conn, _item_path(conn, row["item_id"]))
    return _flag(_require_flag(conn, flag_id))
