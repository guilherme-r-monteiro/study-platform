import json
import sqlite3

from organon.engine.prebuild import queue_prebuild

UNIT_LEFT_PATH = "unit_left_path"


def after_new_version(conn: sqlite3.Connection, path_id: str, version: int, unit_ids: list[str]) -> None:
    units = json.dumps(unit_ids)
    conn.execute(
        "UPDATE item SET status = 'retired', retired_reason = ? WHERE path_id = ? AND status = 'active'"
        " AND unit_id NOT IN (SELECT value FROM json_each(?))",
        (UNIT_LEFT_PATH, path_id, units),
    )
    conn.execute(
        "UPDATE item SET status = 'active', retired_reason = NULL WHERE path_id = ? AND status = 'retired'"
        " AND retired_reason = ? AND unit_id IN (SELECT value FROM json_each(?))",
        (path_id, UNIT_LEFT_PATH, units),
    )
    queue_prebuild(conn, path_id)
