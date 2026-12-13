import hashlib
import sqlite3
from pathlib import Path

from fastapi import UploadFile
from pydantic import BaseModel

from organon import clock
from organon.api.registry import OpContext
from organon.engine.file_types import FILE_FIELD, HEAD_BYTES, MAX_FILE_BYTES, extension_of, require_media_type
from organon.engine.input_files import NewInputFile, file_url, insert_file, new_file_id, stored_path
from organon.errors import ErrorCode, Invalid, NotFound
from organon.store.db import subject_dir
from organon.store.paths import path_database

CHUNK_BYTES = 1024 * 1024
ITEM_FIELD = "item_id"
TOO_LARGE_MESSAGE = "the file is larger than 200 MB"


class UploadedFile(BaseModel):
    file_id: str
    media_type: str
    bytes: int
    sha256: str
    url: str


def _require_item(conn: sqlite3.Connection, item_id: str) -> None:
    if conn.execute("SELECT 1 FROM item WHERE id = ?", (item_id,)).fetchone() is None:
        raise NotFound(ErrorCode.UNKNOWN_ITEM, f"no item {item_id}", ITEM_FIELD)


def _peek(upload: UploadFile) -> bytes:
    head = upload.file.read(HEAD_BYTES)
    upload.file.seek(0)
    return head


def _write_hashed(upload: UploadFile, target: Path) -> tuple[int, str]:
    digest = hashlib.sha256()
    written = 0
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        with target.open("wb") as stream:
            while chunk := upload.file.read(CHUNK_BYTES):
                written += len(chunk)
                if written > MAX_FILE_BYTES:
                    raise Invalid(ErrorCode.FILE_TOO_LARGE, TOO_LARGE_MESSAGE, FILE_FIELD)
                digest.update(chunk)
                stream.write(chunk)
    except Invalid:
        target.unlink(missing_ok=True)
        raise
    return written, digest.hexdigest()


def store_input_file(context: OpContext, subject_id: str, item_id: str, upload: UploadFile) -> UploadedFile:
    with path_database(context.settings.home, subject_id) as conn:
        _require_item(conn, item_id)
        media_type = require_media_type(_peek(upload), upload.content_type, upload.filename or "")
        file_id = new_file_id()
        relative = stored_path(file_id, extension_of(media_type))
        target = subject_dir(context.settings.home, subject_id) / relative
        size, sha256 = _write_hashed(upload, target)
        try:
            insert_file(conn, NewInputFile(file_id, relative, media_type, size, sha256, clock.now()))
        except sqlite3.Error:
            target.unlink(missing_ok=True)
            raise
    return UploadedFile(file_id=file_id, media_type=media_type, bytes=size, sha256=sha256, url=file_url(subject_id, relative))
