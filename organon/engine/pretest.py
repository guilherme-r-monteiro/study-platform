import json
import sqlite3

from organon.engine.session_builder import PRETEST_CONTEXT, SessionEntry
from organon.items.flag_filter import not_flagged


def new_units(conn: sqlite3.Connection, path_id: str) -> list[str]:
    rows = conn.execute(
        "SELECT pu.unit_id FROM path p JOIN path_unit pu ON pu.path_id = p.id AND pu.version = p.current_version"
        " WHERE p.id = ? AND NOT EXISTS (SELECT 1 FROM input WHERE unit_id = pu.unit_id AND context <> 'pretest')"
        " ORDER BY pu.ordinal",
        (path_id,),
    ).fetchall()
    return [row["unit_id"] for row in rows]


def pretest_entries(conn: sqlite3.Connection, path_id: str, new_unit_ids: list[str]) -> list[SessionEntry]:
    rows = conn.execute(
        "SELECT i.id, i.unit_id FROM item i WHERE i.path_id = ? AND i.status = 'active'"
        " AND i.unit_id IN (SELECT value FROM json_each(?)) AND " + not_flagged("i.id") + " ORDER BY i.rowid",
        (path_id, json.dumps(new_unit_ids)),
    ).fetchall()
    ordered = sorted(rows, key=lambda row: new_unit_ids.index(row["unit_id"]))
    return [
        SessionEntry(item_id=row["id"], unit_id=row["unit_id"], context=PRETEST_CONTEXT, is_new=True)
        for row in ordered
    ]
