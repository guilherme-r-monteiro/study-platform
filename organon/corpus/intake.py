import hashlib
import os
import secrets
import sqlite3
import tempfile
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

import httpx
from pydantic import BaseModel, JsonValue

from organon import clock
from organon.corpus.ingest_entry import ingest_source
from organon.corpus.media_download import fetch_media_page
from organon.corpus.models import (
    AddSourceIn,
    AddSourceOut,
    IngestState,
    ListSourcesIn,
    ListSourcesOut,
    SourceOut,
    SourceType,
)
from organon.errors import DownloadFailed, ErrorCode, Invalid, NotFound
from organon.jobs.runner import JobRunner
from organon.settings import Settings
from organon.store.db import open_subject, subject_dir
from organon.store.registry_file import RegistryFile

ADD_SOURCE_JOB = "add_source"
SOURCE_ID_PREFIX = "src-"
SOURCE_ID_BYTES = 5
RAW_FOLDER = Path("files") / "raw"
STAGING_PREFIX = ".download-"
HTTPS_SCHEME = "https"
TEST_SCHEME = "http"
TEST_HOST = "127.0.0.1"
DOWNLOAD_TIMEOUT_S = 60.0
MAX_DOWNLOAD_BYTES = 2 * 1024**3
CHUNK_BYTES = 1024 * 1024
SQLITE_MAX_INTEGER = 2**63 - 1
READ_ONLY_MODE = 0o444
DEFAULT_EXTENSION = "bin"
EXTENSION_PATTERN_MAX = 8
CONTENT_TYPE_EXTENSIONS = {
    "application/pdf": "pdf",
    "audio/mpeg": "mp3",
    "audio/mp4": "m4a",
    "video/mp4": "mp4",
    "text/html": "html",
    "text/markdown": "md",
    "text/plain": "txt",
}
COURSE_TYPE = SourceType.COURSE
MEDIA_TYPES = (SourceType.AUDIO, SourceType.VIDEO)
MEDIA_PAGE_CONTENT_TYPE = "text/html"


class AddSourceJobArgs(BaseModel):
    subject_id: str
    source_id: str


@dataclass(frozen=True)
class StagedFile:
    path: Path
    sha256: str
    size: int
    extension: str


def check_one_of_url_or_file(body: AddSourceIn) -> None:
    if (body.url is None) == (body.file_path is None):
        raise Invalid(ErrorCode.ONE_OF_URL_OR_FILE, "give exactly one of url and file_path", "url")
    if body.type == COURSE_TYPE and body.url is None:
        raise Invalid(ErrorCode.ONE_OF_URL_OR_FILE, "a course record takes a url", "url")


def check_url(url: str, test_mode: bool) -> None:
    parsed = urlparse(url)
    is_https = parsed.scheme == HTTPS_SCHEME and bool(parsed.hostname)
    is_test_loopback = test_mode and parsed.scheme == TEST_SCHEME and parsed.hostname == TEST_HOST
    if not (is_https or is_test_loopback):
        raise Invalid(ErrorCode.UNSUPPORTED_URL, "only https URLs are accepted", "url")


def check_file(file_path: str) -> Path:
    path = Path(file_path)
    if not (path.is_absolute() and path.is_file() and os.access(path, os.R_OK)):
        raise Invalid(ErrorCode.FILE_NOT_FOUND, "file_path must be an absolute path of a readable file", "file_path")
    return path


def _media_type_of(content_type: str | None) -> str:
    return (content_type or "").split(";")[0].strip().lower()


def choose_extension(name: str, content_type: str | None) -> str:
    suffix = Path(name).suffix.lower().lstrip(".")
    if suffix.isalnum() and len(suffix) <= EXTENSION_PATTERN_MAX:
        return suffix
    return CONTENT_TYPE_EXTENSIONS.get(_media_type_of(content_type), DEFAULT_EXTENSION)


def _new_source_id() -> str:
    return SOURCE_ID_PREFIX + secrets.token_hex(SOURCE_ID_BYTES)


def _check_subject(settings: Settings, subject_id: str) -> None:
    if subject_id not in {entry.subject_id for entry in RegistryFile(settings.home).subjects()}:
        raise NotFound(ErrorCode.UNKNOWN_SUBJECT, f"no subject {subject_id}", "subject_id")


def _check_parent(conn: sqlite3.Connection, parent_id: str | None) -> None:
    if parent_id is None:
        return
    if conn.execute("SELECT 1 FROM source WHERE id = ?", (parent_id,)).fetchone() is None:
        raise NotFound(ErrorCode.UNKNOWN_SOURCE, f"no source {parent_id}", "parent_id")


def _sha256_of_file(path: Path) -> tuple[str, int]:
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(CHUNK_BYTES), b""):
            digest.update(chunk)
            size += len(chunk)
    return digest.hexdigest(), size


def _existing(conn: sqlite3.Connection, column: str, value: str) -> sqlite3.Row | None:
    queries = {
        "sha256": "SELECT id, intake_job_id FROM source WHERE sha256 = ? ORDER BY rowid LIMIT 1",
        "origin_url": "SELECT id, intake_job_id FROM source WHERE origin_url = ? ORDER BY rowid LIMIT 1",
    }
    return conn.execute(queries[column], (value,)).fetchone()


def _duplicate_answer(row: sqlite3.Row) -> AddSourceOut:
    return AddSourceOut(source_id=row["id"], job_id=row["intake_job_id"], duplicate=True)


def _insert(
    conn: sqlite3.Connection,
    body: AddSourceIn,
    source_id: str,
    sha256: str | None = None,
    size: int | None = None,
) -> None:
    conn.execute(
        "INSERT INTO source (id, title, type, language, origin_url, origin_path, entered_at, sha256, bytes,"
        " parent_id, license_note, ingestor) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            source_id,
            body.title,
            body.type,
            body.language,
            body.url,
            body.file_path,
            clock.now().isoformat(),
            sha256,
            size,
            body.parent_id,
            body.license_note,
            body.ingestor,
        ),
    )
    conn.commit()


def _submit_intake(
    conn: sqlite3.Connection, runner: JobRunner, subject_id: str, source_id: str
) -> AddSourceOut:
    args = AddSourceJobArgs(subject_id=subject_id, source_id=source_id).model_dump()
    try:
        job_id = runner.submit(subject_id, ADD_SOURCE_JOB, args)
    except Exception:
        conn.execute("DELETE FROM source WHERE id = ?", (source_id,))
        conn.commit()
        raise
    conn.execute("UPDATE source SET intake_job_id = ? WHERE id = ?", (job_id, source_id))
    conn.commit()
    return AddSourceOut(source_id=source_id, job_id=job_id, duplicate=False)


def _add_course(conn: sqlite3.Connection, body: AddSourceIn) -> AddSourceOut:
    existing = _existing(conn, "origin_url", str(body.url))
    if existing is not None:
        return _duplicate_answer(existing)
    source_id = _new_source_id()
    _insert(conn, body, source_id)
    return AddSourceOut(source_id=source_id, job_id=None, duplicate=False)


def _add_local_file(conn: sqlite3.Connection, runner: JobRunner, body: AddSourceIn, path: Path) -> AddSourceOut:
    sha256, size = _sha256_of_file(path)
    existing = _existing(conn, "sha256", sha256)
    if existing is not None:
        return _duplicate_answer(existing)
    source_id = _new_source_id()
    _insert(conn, body, source_id, sha256, size)
    return _submit_intake(conn, runner, body.subject_id, source_id)


def _add_url(conn: sqlite3.Connection, runner: JobRunner, body: AddSourceIn) -> AddSourceOut:
    existing = _existing(conn, "origin_url", str(body.url))
    if existing is not None:
        return _duplicate_answer(existing)
    source_id = _new_source_id()
    _insert(conn, body, source_id)
    return _submit_intake(conn, runner, body.subject_id, source_id)


def add_source(body: AddSourceIn, settings: Settings, runner: JobRunner) -> AddSourceOut:
    check_one_of_url_or_file(body)
    path = check_file(body.file_path) if body.file_path is not None else None
    if body.url is not None:
        check_url(body.url, settings.test_mode)
    _check_subject(settings, body.subject_id)
    conn = open_subject(settings.home, body.subject_id)
    try:
        _check_parent(conn, body.parent_id)
        if body.type == COURSE_TYPE:
            return _add_course(conn, body)
        if path is not None:
            return _add_local_file(conn, runner, body, path)
        return _add_url(conn, runner, body)
    finally:
        conn.close()


def _write_chunks(chunks: Iterable[bytes], raw_dir: Path) -> tuple[Path, str, int]:
    digest = hashlib.sha256()
    size = 0
    handle, name = tempfile.mkstemp(dir=raw_dir, prefix=STAGING_PREFIX)
    staged = Path(name)
    try:
        with os.fdopen(handle, "wb") as stream:
            for chunk in chunks:
                size += len(chunk)
                if size > MAX_DOWNLOAD_BYTES:
                    raise DownloadFailed(f"file is larger than {MAX_DOWNLOAD_BYTES} bytes")
                digest.update(chunk)
                stream.write(chunk)
    except BaseException:
        staged.unlink(missing_ok=True)
        raise
    return staged, digest.hexdigest(), size


def _read_chunks(path: Path) -> Iterable[bytes]:
    with path.open("rb") as stream:
        yield from iter(lambda: stream.read(CHUNK_BYTES), b"")


def _stage_local(path: Path, raw_dir: Path) -> StagedFile:
    staged, sha256, size = _write_chunks(_read_chunks(path), raw_dir)
    return StagedFile(staged, sha256, size, choose_extension(path.name, None))


def _stage_media_page(url: str, raw_dir: Path) -> StagedFile:
    with tempfile.TemporaryDirectory(dir=raw_dir, prefix=STAGING_PREFIX) as download_dir:
        return _stage_local(fetch_media_page(url, Path(download_dir)), raw_dir)


def _stage_url(url: str, raw_dir: Path, source_type: str) -> StagedFile:
    try:
        with httpx.stream("GET", url, follow_redirects=True, timeout=DOWNLOAD_TIMEOUT_S) as response:
            if response.status_code >= 400:
                raise DownloadFailed(f"HTTP {response.status_code} for {url}")
            content_type = response.headers.get("content-type")
            if source_type in MEDIA_TYPES and _media_type_of(content_type) == MEDIA_PAGE_CONTENT_TYPE:
                return _stage_media_page(url, raw_dir)
            extension = choose_extension(urlparse(url).path, content_type)
            staged, sha256, size = _write_chunks(response.iter_bytes(CHUNK_BYTES), raw_dir)
    except httpx.HTTPError as error:
        raise DownloadFailed(f"{type(error).__name__}: {error} for {url}") from error
    return StagedFile(staged, sha256, size, extension)


def _stage(row: sqlite3.Row, raw_dir: Path) -> StagedFile:
    if row["origin_url"] is not None:
        return _stage_url(row["origin_url"], raw_dir, row["type"])
    return _stage_local(Path(row["origin_path"]), raw_dir)


def _store_raw(staged: StagedFile, raw_dir: Path) -> str:
    final = raw_dir / f"{staged.sha256}.{staged.extension}"
    if final.exists():
        staged.path.unlink(missing_ok=True)
    else:
        os.replace(staged.path, final)
        final.chmod(READ_ONLY_MODE)
    return (RAW_FOLDER / final.name).as_posix()


def _merge_into(conn: sqlite3.Connection, source_id: str, existing_id: str) -> dict[str, JsonValue]:
    conn.execute("UPDATE source SET parent_id = ? WHERE parent_id = ?", (existing_id, source_id))
    conn.execute("DELETE FROM source WHERE id = ?", (source_id,))
    conn.commit()
    return {"source_id": existing_id, "duplicate": True}


def add_source_job(
    settings: Settings, conn: sqlite3.Connection, args: JsonValue, report_progress: Callable[[float], None]
) -> JsonValue:
    job_args = AddSourceJobArgs.model_validate(args)
    row = conn.execute("SELECT * FROM source WHERE id = ?", (job_args.source_id,)).fetchone()
    if row is None:
        raise NotFound(ErrorCode.UNKNOWN_SOURCE, f"no source {job_args.source_id}", "source_id")
    raw_dir = subject_dir(settings.home, job_args.subject_id) / RAW_FOLDER
    raw_dir.mkdir(parents=True, exist_ok=True)
    staged = _stage(row, raw_dir)
    try:
        twin = conn.execute(
            "SELECT id FROM source WHERE sha256 = ? AND id != ?", (staged.sha256, row["id"])
        ).fetchone()
        if twin is not None:
            return _merge_into(conn, row["id"], twin["id"])
        raw_path = _store_raw(staged, raw_dir)
    finally:
        staged.path.unlink(missing_ok=True)
    conn.execute(
        "UPDATE source SET sha256 = ?, bytes = ?, raw_path = ? WHERE id = ?",
        (staged.sha256, staged.size, raw_path, row["id"]),
    )
    conn.commit()
    ingest = ingest_source(conn, row["id"], row["ingestor"])
    return {"source_id": row["id"], "duplicate": False, "ingest": ingest}


NO_LIMIT = -1
LIST_SQL = """
SELECT s.rowid AS position, s.*,
  (SELECT j.state FROM job j WHERE json_extract(j.args_json, '$.source_id') = s.id
   ORDER BY j.created_at DESC, j.rowid DESC LIMIT 1) AS job_state
FROM source s WHERE s.rowid > ? ORDER BY s.rowid LIMIT ?
"""


def _ingest_state(row: sqlite3.Row) -> IngestState:
    if row["type"] == COURSE_TYPE:
        return IngestState.DONE
    return IngestState(row["job_state"] or IngestState.QUEUED)


def _source_out(row: sqlite3.Row) -> SourceOut:
    return SourceOut(
        source_id=row["id"],
        title=row["title"],
        type=SourceType(row["type"]),
        language=row["language"],
        origin_url=row["origin_url"],
        origin_path=row["origin_path"],
        entered_at=row["entered_at"],
        sha256=row["sha256"],
        bytes=row["bytes"],
        license_note=row["license_note"],
        parent_id=row["parent_id"],
        ingest_state=_ingest_state(row),
    )


def _after(cursor: str | None) -> int:
    if cursor is None:
        return 0
    digits = cursor.isascii() and cursor.isdigit() and len(cursor) <= len(str(SQLITE_MAX_INTEGER))
    if not digits or int(cursor) > SQLITE_MAX_INTEGER:
        raise Invalid(ErrorCode.INVALID_CURSOR, "cursor is not a value from a previous answer", "cursor")
    return int(cursor)


def all_sources(conn: sqlite3.Connection) -> list[SourceOut]:
    return [_source_out(row) for row in conn.execute(LIST_SQL, (0, NO_LIMIT)).fetchall()]


def list_sources(body: ListSourcesIn, settings: Settings) -> ListSourcesOut:
    _check_subject(settings, body.subject_id)
    conn = open_subject(settings.home, body.subject_id)
    try:
        rows = conn.execute(LIST_SQL, (_after(body.cursor), body.limit + 1)).fetchall()
    finally:
        conn.close()
    page = rows[: body.limit]
    more = len(rows) > body.limit
    return ListSourcesOut(
        sources=[_source_out(row) for row in page],
        next_cursor=str(page[-1]["position"]) if more else None,
    )
