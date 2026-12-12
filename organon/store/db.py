import sqlite3
from pathlib import Path

from organon.store.registry_file import RegistryFile, SubjectKind

DATABASE_NAME = "subject.sqlite"
BUSY_TIMEOUT_MS = 5000


def subject_dir(home: Path, subject_id: str) -> Path:
    return home / "subjects" / subject_id


def database_path(home: Path, subject_id: str) -> Path:
    entry = RegistryFile(home).find(subject_id)
    if entry is not None and entry.kind == SubjectKind.LEGACY and entry.db_path:
        return Path(entry.db_path)
    return subject_dir(home, subject_id) / DATABASE_NAME


def connect(path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute(f"PRAGMA busy_timeout = {BUSY_TIMEOUT_MS}")
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def open_subject(home: Path, subject_id: str) -> sqlite3.Connection:
    return connect(database_path(home, subject_id))


def subject_id_of(conn: sqlite3.Connection) -> str:
    file = conn.execute("PRAGMA database_list").fetchone()["file"]
    return Path(file).parent.name
