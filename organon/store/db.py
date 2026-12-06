import sqlite3
from pathlib import Path

DATABASE_NAME = "subject.sqlite"
BUSY_TIMEOUT_MS = 5000


def subject_dir(home: Path, subject_id: str) -> Path:
    return home / "subjects" / subject_id


def open_subject(home: Path, subject_id: str) -> sqlite3.Connection:
    conn = sqlite3.connect(subject_dir(home, subject_id) / DATABASE_NAME, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute(f"PRAGMA busy_timeout = {BUSY_TIMEOUT_MS}")
    conn.execute("PRAGMA foreign_keys = ON")
    return conn
