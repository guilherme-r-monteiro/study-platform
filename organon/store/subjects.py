import secrets
from pathlib import Path

from organon.store.db import open_subject, subject_dir
from organon.store.migrations import migrate
from organon.store.registry_file import RegistryFile, SubjectEntry

SUBJECT_ID_PREFIX = "s-"
SUBJECT_ID_BYTES = 4
SUBJECT_FOLDERS = ("backups", "files/raw", "files/figures", "files/inputs", "files/speech")


def new_subject_id() -> str:
    return SUBJECT_ID_PREFIX + secrets.token_hex(SUBJECT_ID_BYTES)


def create_subject(home: Path, title: str, language: str) -> str:
    subject_id = new_subject_id()
    folder = subject_dir(home, subject_id)
    for name in SUBJECT_FOLDERS:
        (folder / name).mkdir(parents=True, exist_ok=True)
    conn = open_subject(home, subject_id)
    try:
        migrate(conn, folder)
    finally:
        conn.close()
    RegistryFile(home).add_subject(SubjectEntry(subject_id=subject_id, title=title, language=language))
    return subject_id
