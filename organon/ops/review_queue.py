import json
import secrets
import sqlite3
from datetime import datetime

from pydantic import BaseModel, Field, JsonValue, StrictInt

from organon import clock
from organon.api.registry import OpContext, operation
from organon.engine.grade_service import rubric_result
from organon.engine.input_files import FileRef, files_of_input
from organon.engine.rating_policy import rating_from_grade
from organon.engine.recorder import GRADE_ID_PREFIX, ID_BYTES
from organon.errors import Conflict, ErrorCode, Invalid, NotFound
from organon.items.rubric import MAX_COMMENT_CHARS, Rubric, level_index, parse_rubric
from organon.items.validate import enabled_types
from organon.plugins.core import require_path
from organon.records import cursor as page_cursor
from organon.store.paths import path_database

DEFAULT_QUEUE_LIMIT = 50
MAX_QUEUE_LIMIT = 500
INPUT_FIELD = "input_id"
LEVELS_FIELD = "levels"
QUEUE_SQL = """
SELECT i.*, it.rubric_json FROM input i JOIN item it ON it.id = i.item_id
WHERE it.path_id = ? AND it.rubric_json IS NOT NULL
  AND EXISTS (SELECT 1 FROM grade g WHERE g.input_id = i.id AND g.grader = 'self')
  AND NOT EXISTS (SELECT 1 FROM grade g WHERE g.input_id = i.id AND g.grader = 'agent')
"""


class ReviewQueueInput(BaseModel):
    subject_id: str
    path_id: str
    limit: int = Field(default=DEFAULT_QUEUE_LIMIT, ge=1, le=MAX_QUEUE_LIMIT)
    cursor: str | None = None


class SelfCriterion(BaseModel):
    criterion_id: str
    level: int
    score: float


class SelfGrade(BaseModel):
    score: float
    rating: int
    criteria: list[SelfCriterion]


class QueuedInput(BaseModel):
    input_id: str
    item_id: str
    unit_id: str
    at: str
    content: dict[str, JsonValue]
    files: list[FileRef]
    rubric: dict[str, JsonValue]
    self_grade: SelfGrade


class ReviewQueueOut(BaseModel):
    inputs: list[QueuedInput]
    next_cursor: str | None


class PutAgentGradeInput(BaseModel):
    subject_id: str
    input_id: str
    levels: dict[str, StrictInt]
    comment: str = Field(max_length=MAX_COMMENT_CHARS)


class PutAgentGradeOut(BaseModel):
    grade_id: str
    score: float


def _order_key(row: sqlite3.Row) -> tuple[datetime, str]:
    return datetime.fromisoformat(row["started_at"]), row["id"]


def _self_grade(conn: sqlite3.Connection, input_id: str, rubric: Rubric) -> SelfGrade:
    row = conn.execute("SELECT * FROM grade WHERE input_id = ? AND grader = 'self' ORDER BY rowid LIMIT 1", (input_id,)).fetchone()
    by_id = {criterion.id: criterion for criterion in rubric.criteria}
    criteria = [
        SelfCriterion(
            criterion_id=entry["criterion"],
            level=level_index(by_id[entry["criterion"]], entry["level"]),
            score=entry["points"],
        )
        for entry in json.loads(row["criteria_json"] or "[]")
        if entry["criterion"] in by_id and entry["level"]
    ]
    return SelfGrade(score=row["score"], rating=row["rating"], criteria=criteria)


def _queued(conn: sqlite3.Connection, subject_id: str, row: sqlite3.Row) -> QueuedInput:
    rubric = json.loads(row["rubric_json"])
    return QueuedInput(
        input_id=row["id"],
        item_id=row["item_id"],
        unit_id=row["unit_id"],
        at=row["started_at"],
        content=json.loads(row["content_json"]),
        files=files_of_input(conn, subject_id, row["id"]),
        rubric=rubric,
        self_grade=_self_grade(conn, row["id"], parse_rubric(rubric)),
    )


def _after(rows: list[sqlite3.Row], cursor: str | None) -> list[sqlite3.Row]:
    if cursor is None:
        return rows
    at, row_id = page_cursor.decode(cursor)
    last = (datetime.fromisoformat(at), row_id)
    return [row for row in rows if _order_key(row) > last]


@operation("get_review_queue", who={"agent"}, writes=False)
def get_review_queue(body: ReviewQueueInput, context: OpContext) -> ReviewQueueOut:
    with path_database(context.settings.home, body.subject_id) as conn:
        require_path(conn, body.path_id)
        rows = sorted(conn.execute(QUEUE_SQL, (body.path_id,)).fetchall(), key=_order_key)
        remaining = _after(rows, body.cursor)
        page = remaining[: body.limit]
        last = page[-1] if len(remaining) > body.limit else None
        return ReviewQueueOut(
            inputs=[_queued(conn, body.subject_id, row) for row in page],
            next_cursor=page_cursor.encode(last["started_at"], last["id"]) if last else None,
        )


def _require_input(conn: sqlite3.Connection, input_id: str) -> sqlite3.Row:
    row = conn.execute(
        "SELECT i.id, it.path_id, it.type_id, it.type_major, it.rubric_json FROM input i"
        " LEFT JOIN item it ON it.id = i.item_id WHERE i.id = ?",
        (input_id,),
    ).fetchone()
    if row is None:
        raise NotFound(ErrorCode.UNKNOWN_INPUT, f"no input {input_id}", INPUT_FIELD)
    if row["rubric_json"] is None:
        raise Invalid(ErrorCode.SCHEMA_VIOLATION, f"input {input_id} has no rubric", INPUT_FIELD)
    return row


def _require_no_agent_grade(conn: sqlite3.Connection, input_id: str) -> None:
    if conn.execute("SELECT 1 FROM grade WHERE input_id = ? AND grader = 'agent'", (input_id,)).fetchone():
        raise Conflict(ErrorCode.DUPLICATE, f"input {input_id} has an agent grade", INPUT_FIELD)


def _thresholds(conn: sqlite3.Connection, row: sqlite3.Row, context: OpContext) -> dict[str, float]:
    info = enabled_types(conn, row["path_id"], context.settings.home).get(f"{row['type_id']}@{row['type_major']}")
    if info is None:
        raise Invalid(ErrorCode.ITEM_TYPE_NOT_ENABLED, "the item type is not enabled for its path", INPUT_FIELD)
    return info.thresholds.model_dump()


@operation("put_agent_grade", who={"agent"}, writes=True)
def put_agent_grade(body: PutAgentGradeInput, context: OpContext) -> PutAgentGradeOut:
    with path_database(context.settings.home, body.subject_id) as conn:
        row = _require_input(conn, body.input_id)
        _require_no_agent_grade(conn, body.input_id)
        result = rubric_result(json.loads(row["rubric_json"]), dict(body.levels), LEVELS_FIELD)
        rating = rating_from_grade(result.score, None, **_thresholds(conn, row, context))
        grade_id = GRADE_ID_PREFIX + secrets.token_hex(ID_BYTES)
        conn.execute("BEGIN IMMEDIATE")
        try:
            conn.execute(
                "INSERT INTO grade (id, input_id, grader, score, rating, steps_json, criteria_json, feedback, comment,"
                " graded_at) VALUES (?, ?, 'agent', ?, ?, NULL, ?, ?, ?, ?)",
                (
                    grade_id,
                    body.input_id,
                    result.score,
                    rating,
                    json.dumps([level.model_dump() for level in result.criteria or []], ensure_ascii=False),
                    result.feedback,
                    body.comment,
                    clock.now().isoformat(),
                ),
            )
        except sqlite3.IntegrityError as error:
            raise Conflict(ErrorCode.DUPLICATE, f"input {body.input_id} has an agent grade", INPUT_FIELD) from error
    return PutAgentGradeOut(grade_id=grade_id, score=result.score)
