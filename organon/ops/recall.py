import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from organon import clock
from organon.api.registry import OpContext, operation
from organon.engine import unit_recall
from organon.engine.idea_units import IdeaUnit
from organon.engine.legacy_unit_seed import seed_from_cycles
from organon.engine.unit_first_due import ENABLED_KEY, unit_recall_enabled
from organon.errors import Conflict, ErrorCode
from organon.plugins.core import require_path
from organon.store.db import open_subject
from organon.store.paths import path_database
from organon.store.registry_file import RegistryFile, SubjectKind

STARTED_AT_KEY = "unit_recall.started_at"

TranscriptState = Literal["none", "queued", "running", "done", "failed"]


class IdeaUnitOut(BaseModel):
    index: int
    text: str
    passage_ids: list[str]


class StartRecallInput(BaseModel):
    subject_id: str
    path_id: str
    unit_id: str
    mode: Literal["spoken", "written"]


class StartRecallOut(BaseModel):
    recall_id: str
    unit_id: str
    mode: Literal["spoken", "written"]
    idea_units: list[IdeaUnitOut]
    idea_source: Literal["card", "passages"]


class RecallRefInput(BaseModel):
    subject_id: str
    recall_id: str


class GetRecallOut(BaseModel):
    recall_id: str
    unit_id: str
    mode: Literal["spoken", "written"]
    transcript_state: TranscriptState
    transcript: str | None
    idea_units: list[IdeaUnitOut]
    finished: bool
    input_id: str | None


class FinishRecallInput(BaseModel):
    subject_id: str
    recall_id: str
    marked: list[int]
    text: str | None = None
    seconds: float = Field(ge=0)


class FinishRecallOut(BaseModel):
    input_id: str
    score: float
    rating: int
    marked_count: int
    idea_count: int
    next_due: str | None


class ListDueInput(BaseModel):
    subject_id: str
    path_id: str


class DueUnitOut(BaseModel):
    unit_id: str
    title: str
    due: str


class ListDueOut(BaseModel):
    units: list[DueUnitOut]


class SubjectRefInput(BaseModel):
    subject_id: str


class UnitRecallStateOut(BaseModel):
    enabled: bool
    started_at: str | None
    legacy: bool


class StartUnitRecallOut(BaseModel):
    seeded_units: int
    started_at: str


@contextmanager
def subject_connection(context: OpContext, subject_id: str) -> Iterator[sqlite3.Connection]:
    entry = RegistryFile(context.settings.home).find(subject_id)
    if entry is not None and entry.kind == SubjectKind.LEGACY:
        conn = open_subject(context.settings.home, subject_id)
        try:
            with conn:
                yield conn
        finally:
            conn.close()
        return
    with path_database(context.settings.home, subject_id) as conn:
        yield conn


def _is_legacy(context: OpContext, subject_id: str) -> bool:
    entry = RegistryFile(context.settings.home).find(subject_id)
    return entry is not None and entry.kind == SubjectKind.LEGACY


def _idea_out(units: list[IdeaUnit]) -> list[IdeaUnitOut]:
    return [IdeaUnitOut(index=u.index, text=u.text, passage_ids=list(u.passage_ids)) for u in units]


@operation("start_recall", who={"web"}, writes=True)
def start_recall(body: StartRecallInput, context: OpContext) -> StartRecallOut:
    with subject_connection(context, body.subject_id) as conn:
        require_path(conn, body.path_id)
        recall = unit_recall.start(conn, body.unit_id, body.path_id, body.mode)
    return StartRecallOut(
        recall_id=recall.recall_id,
        unit_id=recall.unit_id,
        mode=recall.mode,
        idea_units=_idea_out(recall.idea_units),
        idea_source=recall.idea_source,
    )


@operation("get_recall", who={"web", "agent"}, writes=False)
def get_recall(body: RecallRefInput, context: OpContext) -> GetRecallOut:
    with subject_connection(context, body.subject_id) as conn:
        row = unit_recall.require_recall(conn, body.recall_id)
        return GetRecallOut(
            recall_id=row["id"],
            unit_id=row["unit_id"],
            mode=row["mode"],
            transcript_state=row["transcript_state"],
            transcript=row["transcript"],
            idea_units=_idea_out(unit_recall.stored_idea_units(row)),
            finished=row["input_id"] is not None,
            input_id=row["input_id"],
        )


@operation("finish_recall", who={"web"}, writes=True)
def finish_recall(body: FinishRecallInput, context: OpContext) -> FinishRecallOut:
    with subject_connection(context, body.subject_id) as conn:
        result = unit_recall.finish(conn, body.recall_id, body.marked, body.text, body.seconds)
    return FinishRecallOut(
        input_id=result.input_id,
        score=result.score,
        rating=result.rating,
        marked_count=result.marked_count,
        idea_count=result.idea_count,
        next_due=result.next_due,
    )


@operation("list_due_recalls", who={"web", "agent"}, writes=False)
def list_due_recalls(body: ListDueInput, context: OpContext) -> ListDueOut:
    with subject_connection(context, body.subject_id) as conn:
        due = unit_recall.due_units(conn, body.path_id, clock.now())
    return ListDueOut(units=[DueUnitOut(unit_id=u.unit_id, title=u.title, due=u.due.isoformat()) for u in due])


def _param(conn: sqlite3.Connection, key: str) -> object:
    row = conn.execute("SELECT value_json FROM param WHERE key = ?", (key,)).fetchone()
    return None if row is None else json.loads(row["value_json"])


@operation("get_unit_recall_state", who={"web"}, writes=False)
def get_unit_recall_state(body: SubjectRefInput, context: OpContext) -> UnitRecallStateOut:
    legacy = _is_legacy(context, body.subject_id)
    with subject_connection(context, body.subject_id) as conn:
        started = _param(conn, STARTED_AT_KEY)
        return UnitRecallStateOut(
            enabled=unit_recall_enabled(conn), started_at=started if isinstance(started, str) else None, legacy=legacy
        )


def _set_param(conn: sqlite3.Connection, key: str, value: object, at: datetime) -> None:
    conn.execute(
        "INSERT INTO param (key, value_json, changed_at) VALUES (?, ?, ?)"
        " ON CONFLICT (key) DO UPDATE SET value_json = excluded.value_json, changed_at = excluded.changed_at",
        (key, json.dumps(value), at.isoformat()),
    )


@operation("start_unit_recall", who={"web"}, writes=True, web_confirmation=True)
def start_unit_recall(body: SubjectRefInput, context: OpContext) -> StartUnitRecallOut:
    with subject_connection(context, body.subject_id) as conn:
        if unit_recall_enabled(conn):
            raise Conflict(ErrorCode.ALREADY_STARTED, "unit recall is already started", "subject_id")
        now = clock.now()
        seeded = seed_from_cycles(conn)
        _set_param(conn, ENABLED_KEY, True, now)
        _set_param(conn, STARTED_AT_KEY, now.isoformat(), now)
    return StartUnitRecallOut(seeded_units=seeded, started_at=now.isoformat())
