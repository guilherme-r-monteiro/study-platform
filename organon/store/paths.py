import sqlite3
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from organon.errors import ErrorCode, NotFound
from organon.store.db import open_subject, subject_dir
from organon.store.migrations import migrate
from organon.store.registry_file import RegistryFile, SubjectKind

_migration_lock = threading.Lock()


@contextmanager
def path_database(home: Path, subject_id: str) -> Iterator[sqlite3.Connection]:
    entry = RegistryFile(home).find(subject_id)
    if entry is None:
        raise NotFound(ErrorCode.UNKNOWN_SUBJECT, f"no subject {subject_id}", "subject_id")
    if entry.kind == SubjectKind.LEGACY:
        raise NotFound(ErrorCode.UNKNOWN_PATH, f"subject {subject_id} has no path tables yet", "path_id")
    conn = open_subject(home, subject_id)
    try:
        with _migration_lock:
            migrate(conn, subject_dir(home, subject_id))
        with conn:
            yield conn
    finally:
        conn.close()
