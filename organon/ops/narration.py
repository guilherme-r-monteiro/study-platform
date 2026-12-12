import sqlite3

from pydantic import BaseModel, Field

from organon.api.registry import OpContext, operation
from organon.items import bank
from organon.jobs.runner import queue_job
from organon.settings import Settings
from organon.speech.jobs import SPEECH_JOB, SpeechPlan, plan_speech, speech_ready
from organon.store.paths import path_database

MEDIA_URL = "/media/{subject_id}/speech/{key}.m4a"
LIST_SQL = """
SELECT id, unit_ordinal FROM (
    SELECT n.id AS id, pu.ordinal AS unit_ordinal, 0 AS owner_rank, n.rowid AS owner_order
    FROM narration n JOIN path p ON p.id = :path_id
    JOIN path_unit pu ON pu.path_id = p.id AND pu.version = p.current_version AND pu.unit_id = n.unit_id
    UNION ALL
    SELECT n.id, pu.ordinal, 1, i.rowid
    FROM narration n JOIN item i ON i.id = n.item_id AND i.path_id = :path_id AND i.status = 'active'
    JOIN path p ON p.id = i.path_id
    JOIN path_unit pu ON pu.path_id = p.id AND pu.version = p.current_version AND pu.unit_id = i.unit_id
)
ORDER BY unit_ordinal, owner_rank, owner_order LIMIT :limit OFFSET :offset
"""


class PutNarrationInput(bank.Narration):
    subject_id: str


class PutNarrationOutput(BaseModel):
    narration_id: str
    speech_key: str
    job_id: str | None


class NarrationRefInput(BaseModel):
    subject_id: str
    narration_id: str


class ListNarrationsInput(BaseModel):
    subject_id: str
    path_id: str
    limit: int = Field(default=bank.DEFAULT_LIMIT, ge=1, le=bank.MAX_LIMIT)
    cursor: str | None = None


class SourceLink(BaseModel):
    unit_id: str
    source_id: str


class NarrationOut(BaseModel):
    narration_id: str
    item_id: str | None
    unit_id: str | None
    text: str
    voice: str
    language: str
    speech_key: str
    speech_url: str | None
    seconds: float | None
    source_link: SourceLink


class ListNarrationsOutput(BaseModel):
    narrations: list[NarrationOut]
    next_cursor: str | None


def _unit_of(conn: sqlite3.Connection, narration: sqlite3.Row) -> str:
    if narration["unit_id"] is not None:
        return narration["unit_id"]
    return conn.execute("SELECT unit_id FROM item WHERE id = ?", (narration["item_id"],)).fetchone()["unit_id"]


def _seconds(conn: sqlite3.Connection, settings: Settings, key: str) -> float | None:
    if not speech_ready(conn, settings, key):
        return None
    return conn.execute("SELECT seconds FROM speech_file WHERE key = ?", (key,)).fetchone()["seconds"]


def _narration_out(conn: sqlite3.Connection, settings: Settings, subject_id: str, narration_id: str) -> NarrationOut:
    plan = plan_speech(conn, settings, narration_id)
    narration = conn.execute("SELECT * FROM narration WHERE id = ?", (narration_id,)).fetchone()
    unit_id = _unit_of(conn, narration)
    source_id = conn.execute("SELECT source_id FROM unit WHERE id = ?", (unit_id,)).fetchone()["source_id"]
    seconds = _seconds(conn, settings, plan.key)
    return NarrationOut(
        narration_id=narration_id,
        item_id=narration["item_id"],
        unit_id=narration["unit_id"],
        text=narration["text"],
        voice=plan.voice,
        language=plan.language,
        speech_key=plan.key,
        speech_url=None if seconds is None else MEDIA_URL.format(subject_id=subject_id, key=plan.key),
        seconds=seconds,
        source_link=SourceLink(unit_id=unit_id, source_id=source_id),
    )


def _start_speech(conn: sqlite3.Connection, settings: Settings, plan: SpeechPlan) -> str | None:
    conn.execute("UPDATE narration SET speech_key = ? WHERE id = ?", (plan.key, plan.narration_id))
    if speech_ready(conn, settings, plan.key):
        return None
    return queue_job(conn, SPEECH_JOB, {"narration_id": plan.narration_id})


def store_narration(conn: sqlite3.Connection, settings: Settings, body: bank.Narration) -> PutNarrationOutput:
    stored = bank.put_narration(conn, body)
    plan = plan_speech(conn, settings, stored.narration_id)
    return PutNarrationOutput(
        narration_id=stored.narration_id, speech_key=plan.key, job_id=_start_speech(conn, settings, plan)
    )


@operation("put_narration", who={"agent"}, writes=True)
def put_narration(body: PutNarrationInput, context: OpContext) -> PutNarrationOutput:
    with path_database(context.settings.home, body.subject_id) as conn:
        stored = store_narration(conn, context.settings, body)
    if stored.job_id is not None:
        context.runner.wake_queued()
    return stored


@operation("get_narration", who={"agent", "web"}, writes=False)
def get_narration(body: NarrationRefInput, context: OpContext) -> NarrationOut:
    with path_database(context.settings.home, body.subject_id) as conn:
        return _narration_out(conn, context.settings, body.subject_id, body.narration_id)


@operation("list_narrations", who={"web"}, writes=False)
def list_narrations(body: ListNarrationsInput, context: OpContext) -> ListNarrationsOutput:
    with path_database(context.settings.home, body.subject_id) as conn:
        bank.require_path(conn, body.path_id)
        offset = bank.after_position(body.cursor)
        rows = conn.execute(
            LIST_SQL, {"path_id": body.path_id, "limit": body.limit + 1, "offset": offset}
        ).fetchall()
        page = rows[: body.limit]
        return ListNarrationsOutput(
            narrations=[_narration_out(conn, context.settings, body.subject_id, row["id"]) for row in page],
            next_cursor=str(offset + body.limit) if len(rows) > body.limit else None,
        )
