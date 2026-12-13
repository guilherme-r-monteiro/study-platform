import sqlite3

from pydantic import BaseModel

from organon import clock
from organon.errors import ErrorCode, NotFound

CORE_ITEM_TYPES: tuple[str, ...] = (
    "flashcard",
    "choice",
    "typed-answer",
    "numeric",
    "symbolic",
    "tool-task",
    "steps",
    "parsons",
    "image-regions",
    "timed-drill",
    "practice-task",
)
CORE_MAJOR = 1


class EnabledPlugin(BaseModel):
    plugin_id: str
    major: int


def require_path(conn: sqlite3.Connection, path_id: str) -> None:
    if conn.execute("SELECT 1 FROM path WHERE id = ?", (path_id,)).fetchone() is None:
        raise NotFound(ErrorCode.UNKNOWN_PATH, f"no path {path_id}", "path_id")


def enabled_plugins(conn: sqlite3.Connection, path_id: str) -> list[EnabledPlugin]:
    rows = conn.execute(
        "SELECT plugin_id, major FROM path_plugin WHERE path_id = ? AND disabled_at IS NULL ORDER BY rowid", (path_id,)
    )
    return [EnabledPlugin(plugin_id=row[0], major=row[1]) for row in rows]


def enable_for_path(conn: sqlite3.Connection, path_id: str, plugin_id: str, major: int) -> None:
    if EnabledPlugin(plugin_id=plugin_id, major=major) in enabled_plugins(conn, path_id):
        return
    conn.execute(
        "INSERT INTO path_plugin (path_id, plugin_id, major, enabled_at) VALUES (?, ?, ?, ?)",
        (path_id, plugin_id, major, clock.now().isoformat()),
    )


def disable_for_path(conn: sqlite3.Connection, path_id: str, plugin_id: str, major: int) -> None:
    conn.execute(
        "UPDATE path_plugin SET disabled_at = ? WHERE path_id = ? AND plugin_id = ? AND major = ? AND disabled_at IS NULL",
        (clock.now().isoformat(), path_id, plugin_id, major),
    )


def enable_core_types(conn: sqlite3.Connection, path_id: str) -> None:
    for plugin_id in CORE_ITEM_TYPES:
        enable_for_path(conn, path_id, plugin_id, CORE_MAJOR)
