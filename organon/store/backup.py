import sqlite3
from pathlib import Path

from organon.errors import BackupFailed

INTEGRITY_OK = "ok"


def integrity_check(path: Path) -> str:
    copy = sqlite3.connect(path)
    try:
        return str(copy.execute("PRAGMA integrity_check").fetchone()[0])
    finally:
        copy.close()


def copy_and_check(conn: sqlite3.Connection, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    target = sqlite3.connect(dest)
    try:
        conn.backup(target)
    finally:
        target.close()
    result = integrity_check(dest)
    if result != INTEGRITY_OK:
        raise BackupFailed(f"integrity check of {dest.name} gave {result}")
