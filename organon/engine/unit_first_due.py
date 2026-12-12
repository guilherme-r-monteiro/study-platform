import json
import sqlite3
from datetime import UTC, datetime, time, timedelta

import fsrs

from organon.engine.scheduler import FIXED_CARD_ID

ENABLED_KEY = "unit_recall.enabled"


def unit_recall_enabled(conn: sqlite3.Connection) -> bool:
    row = conn.execute("SELECT value_json FROM param WHERE key = ?", (ENABLED_KEY,)).fetchone()
    return row is not None and bool(json.loads(row["value_json"]))


def next_day_start(at: datetime) -> datetime:
    return datetime.combine(at.date() + timedelta(days=1), time.min, tzinfo=at.tzinfo)


def on_first_study(conn: sqlite3.Connection, path_id: str, unit_id: str, at: datetime) -> None:
    if not unit_recall_enabled(conn):
        return
    due = next_day_start(at)
    empty_state = fsrs.Card(card_id=FIXED_CARD_ID, due=due.astimezone(UTC)).to_dict()
    conn.execute(
        "INSERT OR IGNORE INTO unit_schedule (path_id, unit_id, fsrs_json, due, last_recall) VALUES (?, ?, ?, ?, NULL)",
        (path_id, unit_id, json.dumps(empty_state), due.isoformat()),
    )


def on_first_study_in_paths(conn: sqlite3.Connection, unit_id: str, at: datetime) -> None:
    rows = conn.execute(
        "SELECT p.id FROM path p JOIN path_unit pu ON pu.path_id = p.id AND pu.version = p.current_version"
        " WHERE pu.unit_id = ?",
        (unit_id,),
    ).fetchall()
    for row in rows:
        on_first_study(conn, row["id"], unit_id, at)
