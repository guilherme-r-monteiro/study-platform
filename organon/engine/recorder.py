import json
import secrets
import sqlite3
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from pydantic import JsonValue

from organon import clock
from organon.engine.grade_service import GradedInput
from organon.engine.unit_first_due import on_first_study_in_paths
from organon.errors import ErrorCode, Invalid

INPUT_ID_PREFIX = "in-"
GRADE_ID_PREFIX = "g-"
ID_BYTES = 6


class InputKind(StrEnum):
    ANSWER = "answer"
    SELF_RATING = "self_rating"


class InputContext(StrEnum):
    REVIEW = "review"
    TEST = "test"
    PRETEST = "pretest"
    PRACTICE = "practice"


class WrittenKind(StrEnum):
    SUMMARY = "summary"
    DEBATE = "debate"


class Confidence(StrEnum):
    SURE = "sure"
    NOT_SURE = "not_sure"


@dataclass(frozen=True)
class InputRecord:
    session_id: str | None
    item_id: str
    unit_id: str
    kind: InputKind
    context: InputContext
    content: dict[str, JsonValue]
    plugin_version: str
    confidence: Confidence | None
    started_at: datetime
    seconds: float
    variant: dict[str, JsonValue] | None = None


def validate_confidence(context: InputContext, confidence: Confidence | None) -> None:
    if context == InputContext.TEST and confidence is None:
        raise Invalid(ErrorCode.CONFIDENCE_REQUIRED, "a test answer needs a confidence", "confidence")


def _json(value: JsonValue) -> str | None:
    return None if value is None else json.dumps(value, ensure_ascii=False)


def insert_input(conn: sqlite3.Connection, record: InputRecord) -> str:
    input_id = INPUT_ID_PREFIX + secrets.token_hex(ID_BYTES)
    conn.execute(
        "INSERT INTO input (id, session_id, item_id, unit_id, kind, context, content_json, variant_json,"
        " plugin_version, confidence, started_at, seconds) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            input_id,
            record.session_id,
            record.item_id,
            record.unit_id,
            record.kind,
            record.context,
            _json(record.content),
            _json(record.variant),
            record.plugin_version,
            record.confidence,
            record.started_at.isoformat(),
            record.seconds,
        ),
    )
    return input_id


def _steps_of(graded: GradedInput) -> JsonValue:
    if graded.audio is not None:
        return graded.audio.stored()
    steps = graded.result.steps
    return [step.model_dump(exclude_none=True) for step in steps] if steps is not None else None


def store_input(conn: sqlite3.Connection, record: InputRecord, graded: GradedInput) -> str:
    input_id = insert_input(conn, record)
    result = graded.result
    conn.execute(
        "INSERT INTO grade (id, input_id, grader, score, rating, steps_json, criteria_json, feedback, comment,"
        " graded_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, NULL, ?)",
        (
            GRADE_ID_PREFIX + secrets.token_hex(ID_BYTES),
            input_id,
            graded.grader,
            result.score,
            graded.rating,
            _json(_steps_of(graded)),
            _json([level.model_dump() for level in result.criteria] if result.criteria is not None else None),
            result.feedback,
            clock.now().isoformat(),
        ),
    )
    _note_first_study(conn, record.context, record.unit_id, record.started_at)
    return input_id


def store_metric_values(
    conn: sqlite3.Connection, input_id: str, body: dict[str, JsonValue], content: dict[str, JsonValue]
) -> None:
    given = content["values"]
    specs = body["metrics"]
    if not isinstance(given, dict) or not isinstance(specs, list):
        return
    conn.executemany(
        "INSERT INTO metric_value (input_id, metric, value, unit) VALUES (?, ?, ?, ?)",
        [(input_id, spec["name"], float(given[spec["name"]]), spec["unit"]) for spec in specs if isinstance(spec, dict)],
    )


def _note_first_study(conn: sqlite3.Connection, context: InputContext, unit_id: str, at: datetime) -> None:
    if context != InputContext.PRETEST:
        on_first_study_in_paths(conn, unit_id, at)


def record_written(
    conn: sqlite3.Connection,
    unit_id: str,
    kind: WrittenKind,
    text: str,
    started_at: datetime,
    seconds: float,
    session_id: str | None,
) -> str:
    input_id = INPUT_ID_PREFIX + secrets.token_hex(ID_BYTES)
    conn.execute(
        "INSERT INTO input (id, session_id, item_id, unit_id, kind, context, content_json, started_at, seconds)"
        " VALUES (?, ?, NULL, ?, ?, ?, ?, ?, ?)",
        (
            input_id,
            session_id,
            unit_id,
            kind,
            InputContext.PRACTICE,
            _json({"text": text}),
            started_at.isoformat(),
            seconds,
        ),
    )
    _note_first_study(conn, InputContext.PRACTICE, unit_id, started_at)
    return input_id
