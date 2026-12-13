import secrets
import sqlite3
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path, PurePosixPath

from pydantic import BaseModel, JsonValue

from organon.errors import ErrorCode, Invalid

FILE_ID_PREFIX = "if-"
ID_BYTES = 6
FILES_FIELD = "content.files"
STORED_FOLDER = PurePosixPath("files") / "inputs"
MEDIA_ROOT_FOLDER = "files"


class FileRef(BaseModel):
    file_id: str
    media_type: str
    bytes: int
    url: str


@dataclass(frozen=True)
class NewInputFile:
    file_id: str
    path: str
    media_type: str
    bytes: int
    sha256: str
    uploaded_at: datetime


def new_file_id() -> str:
    return FILE_ID_PREFIX + secrets.token_hex(ID_BYTES)


def stored_path(file_id: str, extension: str) -> str:
    return (STORED_FOLDER / f"{file_id}.{extension}").as_posix()


def file_url(subject_id: str, path: str) -> str:
    relative = PurePosixPath(path).relative_to(MEDIA_ROOT_FOLDER).as_posix()
    return f"/media/{subject_id}/{relative}"


def insert_file(conn: sqlite3.Connection, new: NewInputFile) -> None:
    conn.execute(
        "INSERT INTO input_file (id, input_id, path, media_type, bytes, sha256, uploaded_at)"
        " VALUES (?, NULL, ?, ?, ?, ?, ?)",
        (new.file_id, new.path, new.media_type, new.bytes, new.sha256, new.uploaded_at.isoformat()),
    )


def _ref(subject_id: str, row: sqlite3.Row) -> FileRef:
    return FileRef(file_id=row["id"], media_type=row["media_type"], bytes=row["bytes"], url=file_url(subject_id, row["path"]))


def files_of_input(conn: sqlite3.Connection, subject_id: str, input_id: str) -> list[FileRef]:
    rows = conn.execute("SELECT * FROM input_file WHERE input_id = ? ORDER BY uploaded_at, id", (input_id,)).fetchall()
    return [_ref(subject_id, row) for row in rows]


def file_ids_of(content: dict[str, JsonValue]) -> list[str]:
    files = content.get("files")
    return [file_id for file_id in files if isinstance(file_id, str)] if isinstance(files, list) else []


def require_linkable(conn: sqlite3.Connection, file_ids: list[str]) -> None:
    for index, file_id in enumerate(file_ids):
        row = conn.execute("SELECT input_id FROM input_file WHERE id = ?", (file_id,)).fetchone()
        if row is None:
            raise Invalid(ErrorCode.SCHEMA_VIOLATION, f"no uploaded file {file_id}", f"{FILES_FIELD}[{index}]")
        if row["input_id"] is not None:
            raise Invalid(ErrorCode.SCHEMA_VIOLATION, f"file {file_id} is already linked to an input", f"{FILES_FIELD}[{index}]")


def link_files(conn: sqlite3.Connection, input_id: str, file_ids: list[str]) -> None:
    for index, file_id in enumerate(file_ids):
        linked = conn.execute("UPDATE input_file SET input_id = ? WHERE id = ? AND input_id IS NULL", (input_id, file_id))
        if linked.rowcount != 1:
            raise Invalid(ErrorCode.SCHEMA_VIOLATION, f"file {file_id} cannot be linked", f"{FILES_FIELD}[{index}]")


def stored_file_path(conn: sqlite3.Connection, subject_folder: Path, file_id: str) -> Path | None:
    row = conn.execute("SELECT path FROM input_file WHERE id = ?", (file_id,)).fetchone()
    return subject_folder / row["path"] if row is not None else None
