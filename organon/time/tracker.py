import json
import secrets
import sqlite3
from dataclasses import dataclass
from datetime import date, datetime, timedelta, tzinfo
from enum import StrEnum

from organon.time.active import DEFAULT_IDLE_SECONDS, seconds_per_day
from organon.time.targets import TimeTargetRow, target_minutes

IDLE_SECONDS_KEY = "time.idle_seconds"
FREE_SESSION_PREFIX = "s-"
FREE_SESSION_DEVICE = "computer"
ID_BYTES = 6
SECONDS_PER_MINUTE = 60
MINUTES_DECIMALS = 1


class ActivityKind(StrEnum):
    INPUT = "input"
    SCROLL = "scroll"
    PLAYBACK = "playback"
    FRAME = "frame"
    VISIBLE = "visible"


@dataclass(frozen=True)
class DayTime:
    day: date
    target_minutes: int
    actual_minutes: float


def idle_seconds(conn: sqlite3.Connection) -> int:
    row = conn.execute("SELECT value_json FROM param WHERE key = ?", (IDLE_SECONDS_KEY,)).fetchone()
    return int(json.loads(row[0])) if row else DEFAULT_IDLE_SECONDS


def _open_free_session(conn: sqlite3.Connection, path_id: str, at: datetime) -> str | None:
    rows = conn.execute(
        "SELECT id, started_at FROM session WHERE path_id = ? AND prepared_id IS NULL AND ended_at IS NULL"
        " ORDER BY started_at, rowid",
        (path_id,),
    ).fetchall()
    local_day = at.date()
    return next(
        (row["id"] for row in rows if datetime.fromisoformat(row["started_at"]).astimezone(at.tzinfo).date() == local_day),
        None,
    )


def _make_free_session(conn: sqlite3.Connection, path_id: str, at: datetime) -> str:
    session_id = FREE_SESSION_PREFIX + secrets.token_hex(ID_BYTES)
    conn.execute(
        "INSERT INTO session (id, path_id, prepared_id, device, started_at, queue_json) VALUES (?, ?, NULL, ?, ?, '[]')",
        (session_id, path_id, FREE_SESSION_DEVICE, at.isoformat()),
    )
    return session_id


def record(
    conn: sqlite3.Connection, path_id: str, session_id: str | None, kind: ActivityKind, at: datetime
) -> None:
    target = session_id or _open_free_session(conn, path_id, at) or _make_free_session(conn, path_id, at)
    conn.execute("INSERT INTO activity (session_id, at, kind) VALUES (?, ?, ?)", (target, at.isoformat(), kind.value))


def _beats(conn: sqlite3.Connection, path_id: str) -> list[datetime]:
    rows = conn.execute(
        "SELECT a.at FROM activity a JOIN session s ON s.id = a.session_id WHERE s.path_id = ? ORDER BY a.at",
        (path_id,),
    )
    return [datetime.fromisoformat(row[0]) for row in rows]


def _target_rows(conn: sqlite3.Connection, path_id: str) -> list[TimeTargetRow]:
    rows = conn.execute("SELECT valid_from, weekday, minutes FROM time_target WHERE path_id = ?", (path_id,))
    return [TimeTargetRow(date.fromisoformat(row[0]), row[1], row[2]) for row in rows]


def details(
    conn: sqlite3.Connection, path_id: str, start: date, end: date, idle_seconds: int, tz: tzinfo
) -> list[DayTime]:
    seconds = seconds_per_day(_beats(conn, path_id), idle_seconds, tz)
    targets = _target_rows(conn, path_id)
    days = (start + timedelta(days=offset) for offset in range((end - start).days + 1))
    return [
        DayTime(
            day,
            target_minutes(targets, day),
            round(seconds.get(day, 0.0) / SECONDS_PER_MINUTE, MINUTES_DECIMALS),
        )
        for day in days
    ]
