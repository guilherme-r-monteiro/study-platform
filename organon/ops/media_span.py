import json
import mimetypes
import sqlite3
from enum import StrEnum
from pathlib import PurePosixPath

from pydantic import BaseModel, Field

from organon import clock
from organon.api.media import FILES_FOLDER
from organon.api.registry import OpContext, operation
from organon.corpus.unit_store import live_unit, require_source
from organon.errors import ErrorCode, Invalid
from organon.ops.corpus import subject_db

MEDIA_URL = "/media/{subject_id}/{file_path}"
UNKNOWN_MIME = "application/octet-stream"
VIDEO_MIME_PREFIX = "video/"
START_KEY = "start_s"
END_KEY = "end_s"

POSITION_UPSERT = """
INSERT INTO media_position (unit_id, position_s, saved_at) VALUES (?, ?, ?)
ON CONFLICT (unit_id) DO UPDATE SET position_s = excluded.position_s, saved_at = excluded.saved_at
"""


class MediaType(StrEnum):
    AUDIO = "audio"
    VIDEO = "video"


class MediaUnitIn(BaseModel):
    subject_id: str
    unit_id: str


class SaveMediaPositionIn(MediaUnitIn):
    position_s: float = Field(allow_inf_nan=False)


class MediaSpanOut(BaseModel):
    unit_id: str
    title: str
    source_id: str
    source_title: str
    media_url: str
    media_type: MediaType
    mime: str
    start_s: float
    end_s: float
    last_position_s: float | None


class SaveMediaPositionOut(BaseModel):
    saved: bool
    position_s: float


def _not_media(unit_id: str) -> Invalid:
    return Invalid(ErrorCode.NOT_MEDIA_UNIT, f"unit {unit_id} is not audio or video", "unit_id")


def _span(unit: sqlite3.Row) -> tuple[float, float]:
    start = json.loads(unit["locator_start_json"]).get(START_KEY)
    end = json.loads(unit["locator_end_json"]).get(END_KEY)
    if start is None or end is None:
        raise _not_media(unit["id"])
    return float(start), float(end)


def _media_url(subject_id: str, raw_path: str) -> str:
    file_path = PurePosixPath(raw_path).relative_to(FILES_FOLDER)
    return MEDIA_URL.format(subject_id=subject_id, file_path=file_path)


def _media_type(source_type: str, mime: str) -> MediaType:
    if source_type != MediaType.AUDIO and mime.startswith(VIDEO_MIME_PREFIX):
        return MediaType.VIDEO
    return MediaType.AUDIO


def _last_position(conn: sqlite3.Connection, unit_id: str) -> float | None:
    row = conn.execute("SELECT position_s FROM media_position WHERE unit_id = ?", (unit_id,)).fetchone()
    return None if row is None else row["position_s"]


@operation("get_media_span", who={"web"}, writes=False)
def get_media_span(body: MediaUnitIn, context: OpContext) -> MediaSpanOut:
    with subject_db(context.settings, body.subject_id) as conn:
        unit = live_unit(conn, body.unit_id)
        start_s, end_s = _span(unit)
        source = require_source(conn, unit["source_id"])
        if not source["raw_path"]:
            raise _not_media(body.unit_id)
        mime = mimetypes.guess_type(source["raw_path"])[0] or UNKNOWN_MIME
        return MediaSpanOut(
            unit_id=unit["id"],
            title=unit["title"],
            source_id=source["id"],
            source_title=source["title"],
            media_url=_media_url(body.subject_id, source["raw_path"]),
            media_type=_media_type(source["type"], mime),
            mime=mime,
            start_s=start_s,
            end_s=end_s,
            last_position_s=_last_position(conn, unit["id"]),
        )


@operation("save_media_position", who={"web"}, writes=True)
def save_media_position(body: SaveMediaPositionIn, context: OpContext) -> SaveMediaPositionOut:
    with subject_db(context.settings, body.subject_id) as conn:
        start_s, end_s = _span(live_unit(conn, body.unit_id))
        position_s = min(max(body.position_s, start_s), end_s)
        conn.execute(POSITION_UPSERT, (body.unit_id, position_s, clock.now().isoformat()))
        conn.commit()
    return SaveMediaPositionOut(saved=True, position_s=position_s)
