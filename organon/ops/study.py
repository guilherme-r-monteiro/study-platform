import json
import logging
import secrets
import sqlite3
from datetime import date
from pathlib import Path
from typing import Literal

from pydantic import AwareDatetime, BaseModel, Field, JsonValue

from organon import clock
from organon.api.registry import OpContext, operation
from organon.engine import scheduler
from organon.engine.fading import stored_step_scores
from organon.engine.grade.audio import AudioError, AudioGraderFailed, AudioSegment
from organon.engine.grade_service import GradableItem, GradedInput, grade_input
from organon.engine.grade.model import Recipe
from organon.engine.input_files import file_ids_of, link_files, require_linkable, stored_file_path
from organon.engine.params import current_parameters
from organon.engine.prebuild import (
    PreparedState,
    build_prepared,
    prepared_entries,
    card_state,
    load_study_params,
    mark_stale,
)
from organon.engine.recorder import (
    Confidence,
    InputContext,
    InputKind,
    InputRecord,
    insert_input,
    store_input,
    store_metric_values,
    validate_confidence,
)
from organon.engine.session_builder import (
    STEPS_TYPE,
    UNIT_RECALL_MINUTES,
    UNIT_RECALL_TASK_KIND,
    Device,
    with_hidden_solutions,
)
from organon.engine.unit_recall import due_units
from organon.engine.session_queue import QueueEntry, apply_answer
from organon.engine.variant_state import next_variant, rendered_form, variants_for
from organon.errors import Conflict, ErrorCode, Invalid, NotFound
from organon.items.flag_filter import not_flagged
from organon.items.code_exercise import public_answer
from organon.items.media import with_urls
from organon.items.validate import enabled_types
from organon.plugins.catalog import ItemTypeInfo
from organon.plugins.host import PluginHost
from organon.plugins.services import available_services
from organon.store.db import subject_dir
from organon.store.paths import path_database
from organon.store.registry_file import RegistryFile

logger = logging.getLogger(__name__)
SESSION_ID_PREFIX = "s-"
ID_BYTES = 6
CORRECT_FROM_RATING = 2
GRADER_FAILED = "The grader failed"
GRADER_TOO_SLOW = "The grader took too long"
SCHEDULED_CONTEXTS = frozenset({InputContext.REVIEW, InputContext.TEST})
ACTIVE_STATUS = "active"


class SubjectInput(BaseModel):
    subject_id: str


class GetTodayInput(SubjectInput):
    device: Device


class SessionRefInput(SubjectInput):
    session_id: str


class AnswerInput(SessionRefInput):
    item_id: str


class OpenItemInput(SubjectInput):
    item_id: str
    context: Literal["test", "practice"]
    device: Device


class SubmitInput(SessionRefInput):
    item_id: str
    context: InputContext
    content: dict[str, JsonValue]
    confidence: Confidence | None = None
    started_at: AwareDatetime
    seconds: float = Field(ge=0)


class ItemRefInput(SubjectInput):
    item_id: str


class SessionItem(BaseModel):
    item_id: str
    type: str
    body: dict[str, JsonValue]
    view_url: str
    media: list[JsonValue]
    context: str
    unit_id: str
    self_rated: bool
    accepts_files: bool = False
    host_submit: bool = False
    audio_grader: str | None = None
    rubric: dict[str, JsonValue] | None = None
    variant: dict[str, JsonValue] | None = None


class SessionTask(BaseModel):
    task_kind: str
    ref_id: str
    minutes: float


class SessionOut(BaseModel):
    session_id: str
    prepared_id: str | None
    path_id: str
    items: list[SessionItem]
    pretest: list[SessionItem]
    tasks: list[SessionTask]


class SourceLink(BaseModel):
    item_id: str
    unit_id: str
    source_id: str


class AnswerOut(BaseModel):
    item_id: str
    answer: dict[str, JsonValue]
    source_link: SourceLink


class OpenItemOut(BaseModel):
    session_id: str
    item: SessionItem


class AudioDetail(BaseModel):
    errors: list[AudioError]
    segments: list[AudioSegment]


class GradeOut(BaseModel):
    grader: str
    score: float
    rating: int
    feedback: str
    audio: AudioDetail | None = None


class SubmitOut(BaseModel):
    input_id: str
    grade: GradeOut | None
    grade_error: str | None = None
    correct_answer: dict[str, JsonValue]
    source_link: SourceLink
    requeued: bool
    next_item: SessionItem | None


class ItemScheduleOut(BaseModel):
    due: AwareDatetime | None
    stability: float | None
    difficulty: float | None
    reps: int
    lapses: int
    last_review: AwareDatetime | None


def _type_name(item: sqlite3.Row) -> str:
    return f"{item['type_id']}@{item['type_major']}"


def _require_item(conn: sqlite3.Connection, item_id: str) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM item WHERE id = ?", (item_id,)).fetchone()
    if row is None:
        raise NotFound(ErrorCode.UNKNOWN_ITEM, f"no item {item_id}", "item_id")
    return row


def _require_session(conn: sqlite3.Connection, session_id: str) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM session WHERE id = ?", (session_id,)).fetchone()
    if row is None:
        raise NotFound(
            ErrorCode.UNKNOWN_SESSION, f"no session {session_id}", "session_id"
        )
    return row


def _not_in_session(item_id: str) -> Conflict:
    return Conflict(
        ErrorCode.ITEM_NOT_IN_SESSION,
        f"item {item_id} is not in this session",
        "item_id",
    )


def _queue_of(session: sqlite3.Row) -> list[QueueEntry]:
    return [
        QueueEntry.model_validate(entry) for entry in json.loads(session["queue_json"])
    ]


def _queue_json(queue: list[QueueEntry]) -> str:
    return json.dumps([entry.model_dump() for entry in queue], ensure_ascii=False)


def _type_of(types: dict[str, ItemTypeInfo], item: sqlite3.Row) -> ItemTypeInfo:
    info = types.get(_type_name(item))
    if info is None:
        message = (
            f"item type {_type_name(item)} is not enabled for path {item['path_id']}"
        )
        raise Invalid(ErrorCode.ITEM_TYPE_NOT_ENABLED, message, "item_id")
    return info


def _session_body(
    conn: sqlite3.Connection, item: sqlite3.Row, variant: dict[str, JsonValue] | None
) -> dict[str, JsonValue]:
    body, _ = rendered_form(json.loads(item["body_json"]), {}, variant)
    if _type_name(item) != STEPS_TYPE:
        return body
    return with_hidden_solutions(STEPS_TYPE, body, stored_step_scores(conn, item["id"]))


def _session_item(
    conn: sqlite3.Connection,
    subject_id: str,
    item: sqlite3.Row,
    info: ItemTypeInfo,
    entry: QueueEntry,
) -> SessionItem:
    return SessionItem(
        item_id=item["id"],
        type=_type_name(item),
        body=_session_body(conn, item, entry.variant),
        view_url=info.view_url,
        media=with_urls(conn, subject_id, json.loads(item["media_json"])),
        context=entry.context,
        unit_id=item["unit_id"],
        self_rated=info.self_rated,
        accepts_files=info.accepts_files,
        host_submit=info.host_submit,
        audio_grader=info.audio_grader,
        rubric=json.loads(item["rubric_json"] or "null"),
        variant=entry.variant,
    )


def _queue_items(
    conn: sqlite3.Connection, subject_id: str, path_id: str, queue: list[QueueEntry], home: Path
) -> list[SessionItem]:
    if not queue:
        return []
    types = enabled_types(conn, path_id, home)
    rows = conn.execute(
        "SELECT * FROM item WHERE id IN (SELECT value FROM json_each(?)) AND " + not_flagged("item.id"),
        (json.dumps([entry.item_id for entry in queue]),),
    ).fetchall()
    items = {row["id"]: row for row in rows}
    return [
        _session_item(conn, subject_id, items[entry.item_id], types[_type_name(items[entry.item_id])], entry)
        for entry in queue
        if entry.item_id in items and _type_name(items[entry.item_id]) in types
    ]


def _pretest_of(conn: sqlite3.Connection, session: sqlite3.Row) -> list[QueueEntry]:
    prepared = conn.execute(
        "SELECT * FROM prepared_session WHERE id = ?", (session["prepared_id"],)
    ).fetchone()
    return prepared_entries(prepared).pretest if prepared else []


def _session_out(
    conn: sqlite3.Connection, subject_id: str, session: sqlite3.Row, home: Path
) -> SessionOut:
    path_id = session["path_id"]
    return SessionOut(
        session_id=session["id"],
        prepared_id=session["prepared_id"],
        path_id=path_id,
        items=_queue_items(conn, subject_id, path_id, _queue_of(session), home),
        pretest=_queue_items(conn, subject_id, path_id, _pretest_of(conn, session), home),
        tasks=[
            SessionTask(task_kind=UNIT_RECALL_TASK_KIND, ref_id=unit.unit_id, minutes=UNIT_RECALL_MINUTES)
            for unit in due_units(conn, path_id, clock.now())
        ],
    )


def _source_link(conn: sqlite3.Connection, item: sqlite3.Row) -> SourceLink:
    unit = conn.execute(
        "SELECT source_id FROM unit WHERE id = ?", (item["unit_id"],)
    ).fetchone()
    return SourceLink(
        item_id=item["id"],
        unit_id=item["unit_id"],
        source_id=unit["source_id"] if unit else "",
    )


def _active_path(home: Path, subject_id: str) -> str:
    active = RegistryFile(home).active()
    if active is None or active.subject_id != subject_id:
        raise NotFound(
            ErrorCode.UNKNOWN_PATH,
            f"subject {subject_id} has no active path",
            "subject_id",
        )
    return active.path_id


def _insert_session(
    conn: sqlite3.Connection,
    path_id: str,
    prepared_id: str | None,
    device: Device,
    queue: list[QueueEntry],
) -> sqlite3.Row:
    session_id = SESSION_ID_PREFIX + secrets.token_hex(ID_BYTES)
    conn.execute(
        "INSERT INTO session (id, path_id, prepared_id, device, started_at, queue_json) VALUES (?, ?, ?, ?, ?, ?)",
        (
            session_id,
            path_id,
            prepared_id,
            device,
            clock.now().isoformat(),
            _queue_json(queue),
        ),
    )
    return _require_session(conn, session_id)


def _start_prepared(
    conn: sqlite3.Connection, prepared: sqlite3.Row, device: Device
) -> sqlite3.Row:
    queue = prepared_entries(prepared).items
    conn.execute(
        "UPDATE prepared_session SET state = ? WHERE id = ?",
        (PreparedState.STARTED, prepared["id"]),
    )
    return _insert_session(conn, prepared["path_id"], prepared["id"], device, queue)


def _prepared_row(
    conn: sqlite3.Connection, path_id: str, day: date, device: Device
) -> sqlite3.Row | None:
    return conn.execute(
        "SELECT * FROM prepared_session WHERE path_id = ? AND day = ? AND device = ?",
        (path_id, day.isoformat(), device),
    ).fetchone()


def _today_session(
    conn: sqlite3.Connection, path_id: str, device: Device, home: Path
) -> sqlite3.Row:
    day = clock.now().date()
    prepared = _prepared_row(conn, path_id, day, device)
    if prepared is not None and prepared["state"] == PreparedState.STARTED:
        return conn.execute(
            "SELECT * FROM session WHERE prepared_id = ? ORDER BY rowid DESC LIMIT 1",
            (prepared["id"],),
        ).fetchone()
    if prepared is None or prepared["state"] == PreparedState.STALE:
        build_prepared(
            conn, path_id, day, device, home, frozenset(available_services())
        )
        prepared = _prepared_row(conn, path_id, day, device)
    return _start_prepared(conn, prepared, device)


@operation("get_today", who={"web"}, writes=True)
def get_today(body: GetTodayInput, context: OpContext) -> SessionOut:
    home = context.settings.home
    path_id = _active_path(home, body.subject_id)
    with path_database(home, body.subject_id) as conn:
        conn.execute("BEGIN IMMEDIATE")
        return _session_out(
            conn, body.subject_id, _today_session(conn, path_id, body.device, home), home
        )


@operation("get_session", who={"web"}, writes=False)
def get_session(body: SessionRefInput, context: OpContext) -> SessionOut:
    with path_database(context.settings.home, body.subject_id) as conn:
        return _session_out(
            conn, body.subject_id, _require_session(conn, body.session_id), context.settings.home
        )


@operation("get_answer", who={"web"}, writes=False)
def get_answer(body: AnswerInput, context: OpContext) -> AnswerOut:
    with path_database(context.settings.home, body.subject_id) as conn:
        session = _require_session(conn, body.session_id)
        item = _require_item(conn, body.item_id)
        info = _type_of(
            enabled_types(conn, item["path_id"], context.settings.home), item
        )
        if not info.self_rated:
            message = f"the answer of a {info.type} item comes only after an input"
            raise Conflict(ErrorCode.ANSWER_AFTER_SUBMIT, message, "item_id")
        _, answer = rendered_form({}, json.loads(item["answer_json"]), _variant_for(conn, session, item))
        return AnswerOut(item_id=item["id"], answer=answer, source_link=_source_link(conn, item))


def _variant_for(conn: sqlite3.Connection, session: sqlite3.Row, item: sqlite3.Row) -> dict[str, JsonValue] | None:
    if item["template_json"] is None:
        return None
    entry = next((queued for queued in _queue_of(session) if queued.item_id == item["id"]), None)
    if entry is not None and entry.variant is not None:
        return entry.variant
    stored = conn.execute(
        "SELECT variant_json FROM input WHERE session_id = ? AND item_id = ? AND variant_json IS NOT NULL"
        " ORDER BY rowid DESC LIMIT 1",
        (session["id"], item["id"]),
    ).fetchone()
    if stored is not None:
        return json.loads(stored["variant_json"])
    return next_variant(conn, item["id"], json.loads(item["template_json"]))


def _is_new(conn: sqlite3.Connection, item_id: str) -> bool:
    return (
        conn.execute(
            "SELECT 1 FROM item_schedule WHERE item_id = ?", (item_id,)
        ).fetchone()
        is None
    )


@operation("open_item", who={"web"}, writes=True)
def open_item(body: OpenItemInput, context: OpContext) -> OpenItemOut:
    home = context.settings.home
    with path_database(home, body.subject_id) as conn:
        conn.execute("BEGIN IMMEDIATE")
        item = _require_item(conn, body.item_id)
        if item["status"] != ACTIVE_STATUS:
            raise _not_in_session(body.item_id)
        info = _type_of(enabled_types(conn, item["path_id"], home), item)
        entry = QueueEntry(
            item_id=item["id"],
            unit_id=item["unit_id"],
            context=body.context,
            is_new=_is_new(conn, item["id"]),
            variant=variants_for(conn, [item["id"]]).get(item["id"]),
        )
        session = _insert_session(conn, item["path_id"], None, body.device, [entry])
        return OpenItemOut(
            session_id=session["id"], item=_session_item(conn, body.subject_id, item, info, entry)
        )


def _answerable_item(
    conn: sqlite3.Connection, session: sqlite3.Row, body: SubmitInput
) -> sqlite3.Row:
    item = conn.execute("SELECT * FROM item WHERE id = ?", (body.item_id,)).fetchone()
    if item is None:
        raise _not_in_session(body.item_id)
    if body.context == InputContext.REVIEW:
        if body.item_id not in {entry.item_id for entry in _queue_of(session)}:
            raise _not_in_session(body.item_id)
    elif item["status"] != ACTIVE_STATUS or item["path_id"] != session["path_id"]:
        raise _not_in_session(body.item_id)
    return item


def _first_input(conn: sqlite3.Connection, session_id: str, item_id: str) -> bool:
    found = conn.execute(
        "SELECT 1 FROM input WHERE session_id = ? AND item_id = ?",
        (session_id, item_id),
    )
    return found.fetchone() is None


def _schedule(
    conn: sqlite3.Connection, item: sqlite3.Row, rating: scheduler.ReviewRating
) -> None:
    path = conn.execute(
        "SELECT desired_retention, deadline FROM path WHERE id = ?", (item["path_id"],)
    ).fetchone()
    row = conn.execute(
        "SELECT * FROM item_schedule WHERE item_id = ?", (item["id"],)
    ).fetchone()
    deadline = date.fromisoformat(path["deadline"]) if path["deadline"] else None
    state = scheduler.review(
        card_state(row) if row else None,
        rating,
        clock.now(),
        path["desired_retention"],
        deadline,
        current_parameters(conn)[0],
    )
    conn.execute(
        "INSERT INTO item_schedule (item_id, fsrs_json, due, stability, difficulty, reps, lapses, last_review)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT (item_id) DO UPDATE SET fsrs_json = excluded.fsrs_json,"
        " due = excluded.due, stability = excluded.stability, difficulty = excluded.difficulty,"
        " reps = excluded.reps, lapses = excluded.lapses, last_review = excluded.last_review",
        (
            item["id"],
            state.fsrs_json,
            state.due.isoformat(),
            state.stability,
            state.difficulty,
            state.reps,
            state.lapses,
            state.last_review.isoformat() if state.last_review else None,
        ),
    )


def _record(
    body: SubmitInput, item: sqlite3.Row, info: ItemTypeInfo, variant: dict[str, JsonValue] | None
) -> InputRecord:
    return InputRecord(
        session_id=body.session_id,
        item_id=item["id"],
        unit_id=item["unit_id"],
        kind=InputKind.SELF_RATING if info.self_rated else InputKind.ANSWER,
        context=body.context,
        content=body.content,
        plugin_version=info.version,
        confidence=body.confidence,
        started_at=body.started_at,
        seconds=body.seconds,
        variant=variant,
    )


def _advance_queue(
    conn: sqlite3.Connection, session_id: str, item_id: str, graded: GradedInput
) -> tuple[list[QueueEntry], bool]:
    params = load_study_params(conn)
    session = _require_session(conn, session_id)
    correct = graded.rating >= CORRECT_FROM_RATING
    queue, requeued = apply_answer(
        _queue_of(session), item_id, correct, params.relearn_new, params.relearn_review
    )
    ended_at = session["ended_at"] or (None if queue else clock.now().isoformat())
    conn.execute(
        "UPDATE session SET queue_json = ?, ended_at = ? WHERE id = ?",
        (_queue_json(queue), ended_at, session_id),
    )
    return queue, requeued


def _schedules(context: InputContext, info: ItemTypeInfo) -> bool:
    return context in SCHEDULED_CONTEXTS or info.grade.get("recipe") == Recipe.rubric


def _store_answer(
    conn: sqlite3.Connection,
    body: SubmitInput,
    item: sqlite3.Row,
    info: ItemTypeInfo,
    graded: GradedInput,
    variant: dict[str, JsonValue] | None,
) -> tuple[str, list[QueueEntry], bool]:
    conn.execute("BEGIN IMMEDIATE")
    if _schedules(body.context, info) and _first_input(conn, body.session_id, item["id"]):
        _schedule(conn, item, graded.rating)
        mark_stale(conn, item["path_id"])
    input_id = store_input(conn, _record(body, item, info, variant), graded)
    if info.accepts_files:
        link_files(conn, input_id, file_ids_of(body.content))
    if info.grade.get("recipe") == Recipe.METRICS:
        store_metric_values(conn, input_id, json.loads(item["body_json"]), body.content)
    if body.context == InputContext.PRETEST:
        return input_id, _queue_of(_require_session(conn, body.session_id)), False
    queue, requeued = _advance_queue(conn, body.session_id, item["id"], graded)
    return input_id, queue, requeued


@operation("submit_input", who={"web"}, writes=True)
def submit_input(body: SubmitInput, context: OpContext) -> SubmitOut:
    home = context.settings.home
    validate_confidence(body.context, body.confidence)
    with path_database(home, body.subject_id) as conn:
        session = _require_session(conn, body.session_id)
        item = _answerable_item(conn, session, body)
        info = _type_of(enabled_types(conn, session["path_id"], home), item)
        variant = _variant_for(conn, session, item)
        shown_body, shown_answer = rendered_form(
            json.loads(item["body_json"]), json.loads(item["answer_json"]), variant
        )
        gradable = GradableItem(
            body=shown_body,
            answer=shown_answer,
            rubric=json.loads(item["rubric_json"] or "null"),
            recording=_recording_of(conn, home, body, info),
        )
        try:
            graded = grade_input(PluginHost(context.settings), gradable, info, body.content)
        except AudioGraderFailed as error:
            return _ungraded_out(conn, body, item, info, variant, error)
        if info.accepts_files:
            require_linkable(conn, file_ids_of(body.content))
        input_id, queue, requeued = _store_answer(conn, body, item, info, graded, variant)
        return SubmitOut(
            input_id=input_id,
            grade=GradeOut(
                grader=graded.grader,
                score=graded.result.score,
                rating=graded.rating,
                feedback=graded.result.feedback,
                audio=AudioDetail(**graded.audio.stored()) if graded.audio else None,
            ),
            correct_answer=public_answer(_type_name(item), gradable.answer),
            source_link=_source_link(conn, item),
            requeued=requeued,
            next_item=next(
                iter(_queue_items(conn, body.subject_id, session["path_id"], queue[:1], home)), None
            ),
        )


def _recording_of(conn: sqlite3.Connection, home: Path, body: SubmitInput, info: ItemTypeInfo) -> Path | None:
    file_ids = file_ids_of(body.content)
    if not info.audio_grader or not file_ids:
        return None
    require_linkable(conn, file_ids)
    return stored_file_path(conn, subject_dir(home, body.subject_id), file_ids[0])


def _grader_message(code: str) -> str:
    return GRADER_TOO_SLOW if code == ErrorCode.WORKER_TIMEOUT else GRADER_FAILED


def _ungraded_out(
    conn: sqlite3.Connection,
    body: SubmitInput,
    item: sqlite3.Row,
    info: ItemTypeInfo,
    variant: dict[str, JsonValue] | None,
    error: AudioGraderFailed,
) -> SubmitOut:
    logger.warning("audio grader failed: %s", {"item_id": item["id"], "type": info.type, "code": error.code})
    conn.execute("BEGIN IMMEDIATE")
    input_id = insert_input(conn, _record(body, item, info, variant))
    link_files(conn, input_id, file_ids_of(body.content))
    return SubmitOut(
        input_id=input_id,
        grade=None,
        grade_error=_grader_message(error.code),
        correct_answer={},
        source_link=_source_link(conn, item),
        requeued=False,
        next_item=None,
    )


@operation("get_item_schedule", who={"agent", "web"}, writes=False)
def get_item_schedule(body: ItemRefInput, context: OpContext) -> ItemScheduleOut:
    with path_database(context.settings.home, body.subject_id) as conn:
        _require_item(conn, body.item_id)
        row = conn.execute(
            "SELECT * FROM item_schedule WHERE item_id = ?", (body.item_id,)
        ).fetchone()
    if row is None:
        return ItemScheduleOut(
            due=None,
            stability=None,
            difficulty=None,
            reps=0,
            lapses=0,
            last_review=None,
        )
    state = card_state(row)
    return ItemScheduleOut(
        due=state.due,
        stability=state.stability,
        difficulty=state.difficulty,
        reps=state.reps,
        lapses=state.lapses,
        last_review=state.last_review,
    )
