import json
import secrets
import sqlite3
from dataclasses import dataclass
from datetime import date, datetime
from typing import Literal

import fsrs

from organon import clock
from organon.engine import scheduler
from organon.engine.idea_units import IdeaUnit, IdeaSource, idea_units
from organon.engine.params import current_parameters
from organon.engine.recall_rating import DEFAULT_THRESHOLDS, recall_rating, recall_score
from organon.engine.unit_first_due import unit_recall_enabled
from organon.errors import Conflict, ErrorCode, Invalid, NotFound
from organon.jobs.runner import queue_job

RECALL_ID_PREFIX = "rc-"
INPUT_ID_PREFIX = "in-"
GRADE_ID_PREFIX = "g-"
ID_BYTES = 6
TRANSCRIBE_RECALL_JOB = "transcribe_recall"
THRESHOLDS_KEY = "unit_recall.rating_thresholds"
DEFAULT_RETENTION = 0.90
UNIT_RECALL_CONTEXT = "review"
RECALL_KIND = "recall"
SELF_GRADER = "self"

RecallMode = Literal["spoken", "written"]


@dataclass(frozen=True)
class Recall:
    recall_id: str
    unit_id: str
    mode: RecallMode
    idea_units: list[IdeaUnit]
    idea_source: IdeaSource


@dataclass(frozen=True)
class RecallResult:
    input_id: str
    score: float
    rating: int
    marked_count: int
    idea_count: int
    next_due: str | None


@dataclass(frozen=True)
class DueUnit:
    unit_id: str
    title: str
    due: datetime


def _unit_json(units: list[IdeaUnit]) -> str:
    return json.dumps(
        [{"index": u.index, "text": u.text, "passage_ids": list(u.passage_ids)} for u in units], ensure_ascii=False
    )


def stored_idea_units(row: sqlite3.Row) -> list[IdeaUnit]:
    return [IdeaUnit(e["index"], e["text"], tuple(e["passage_ids"])) for e in json.loads(row["idea_units_json"])]


def require_recall(conn: sqlite3.Connection, recall_id: str) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM recall WHERE id = ?", (recall_id,)).fetchone()
    if row is None:
        raise NotFound(ErrorCode.UNKNOWN_RECALL, f"no recall {recall_id}", "recall_id")
    return row


def start(conn: sqlite3.Connection, unit_id: str, path_id: str, mode: RecallMode) -> Recall:
    in_path = conn.execute(
        "SELECT 1 FROM path p JOIN path_unit pu ON pu.path_id = p.id AND pu.version = p.current_version"
        " WHERE p.id = ? AND pu.unit_id = ?",
        (path_id, unit_id),
    ).fetchone()
    if in_path is None:
        raise NotFound(ErrorCode.UNIT_NOT_IN_PATH, f"unit {unit_id} is not in path {path_id}", "unit_id")
    units, source = idea_units(conn, unit_id)
    recall_id = RECALL_ID_PREFIX + secrets.token_hex(ID_BYTES)
    conn.execute(
        "INSERT INTO recall (id, path_id, unit_id, mode, started_at, transcript_state, idea_units_json)"
        " VALUES (?, ?, ?, ?, ?, 'none', ?)",
        (recall_id, path_id, unit_id, mode, clock.now().isoformat(), _unit_json(units)),
    )
    return Recall(recall_id, unit_id, mode, units, source)


def attach_audio(conn: sqlite3.Connection, recall_id: str, file_path: str, subject_id: str) -> str:
    row = require_recall(conn, recall_id)
    if row["input_id"] is not None:
        raise Conflict(ErrorCode.RECALL_FINISHED, f"recall {recall_id} is finished", "recall_id")
    conn.execute(
        "UPDATE recall SET audio_path = ?, transcript_state = 'queued', transcript = NULL WHERE id = ?",
        (file_path, recall_id),
    )
    return queue_job(conn, TRANSCRIBE_RECALL_JOB, {"recall_id": recall_id, "subject_id": subject_id})


def _check_marked(marked: list[int], idea_count: int) -> None:
    if len(set(marked)) != len(marked):
        raise Invalid(ErrorCode.DUPLICATE_INDEX, "an idea unit index is repeated", "marked")
    unknown = [index for index in marked if not 0 <= index < idea_count]
    if unknown:
        raise Invalid(ErrorCode.UNKNOWN_INDEX, f"no idea unit with index {unknown[0]}", "marked")


def thresholds(conn: sqlite3.Connection) -> tuple[float, ...]:
    row = conn.execute("SELECT value_json FROM param WHERE key = ?", (THRESHOLDS_KEY,)).fetchone()
    return tuple(json.loads(row["value_json"])) if row else DEFAULT_THRESHOLDS


def _path_terms(conn: sqlite3.Connection, path_id: str) -> tuple[float, date | None]:
    row = conn.execute("SELECT desired_retention, deadline FROM path WHERE id = ?", (path_id,)).fetchone()
    if row is None:
        return DEFAULT_RETENTION, None
    return row["desired_retention"], date.fromisoformat(row["deadline"]) if row["deadline"] else None


def card_of(row: sqlite3.Row | None) -> scheduler.CardState | None:
    if row is None:
        return None
    card = fsrs.Card.from_dict(json.loads(row["fsrs_json"]))
    return scheduler.CardState(
        fsrs_json=row["fsrs_json"],
        due=datetime.fromisoformat(row["due"]),
        stability=card.stability,
        difficulty=card.difficulty,
        reps=0 if card.last_review is None else 1,
        lapses=0,
        last_review=card.last_review,
    )


def save_card(conn: sqlite3.Connection, path_id: str, unit_id: str, state: scheduler.CardState, at: datetime) -> None:
    conn.execute(
        "INSERT INTO unit_schedule (path_id, unit_id, fsrs_json, due, last_recall) VALUES (?, ?, ?, ?, ?)"
        " ON CONFLICT (path_id, unit_id) DO UPDATE SET fsrs_json = excluded.fsrs_json, due = excluded.due,"
        " last_recall = excluded.last_recall",
        (path_id, unit_id, state.fsrs_json, state.due.isoformat(), at.isoformat()),
    )


def _schedule(conn: sqlite3.Connection, row: sqlite3.Row, rating: int, now: datetime) -> str | None:
    if not unit_recall_enabled(conn):
        return None
    retention, deadline = _path_terms(conn, row["path_id"])
    existing = conn.execute(
        "SELECT * FROM unit_schedule WHERE path_id = ? AND unit_id = ?", (row["path_id"], row["unit_id"])
    ).fetchone()
    state = scheduler.review(
        card_of(existing), rating, now, retention, deadline, current_parameters(conn)[0]  # type: ignore[arg-type]
    )
    save_card(conn, row["path_id"], row["unit_id"], state, now)
    return state.due.isoformat()


def _store_input(conn: sqlite3.Connection, row: sqlite3.Row, content: dict[str, object], seconds: float) -> str:
    input_id = INPUT_ID_PREFIX + secrets.token_hex(ID_BYTES)
    conn.execute(
        "INSERT INTO input (id, session_id, item_id, unit_id, kind, context, content_json, started_at, seconds)"
        " VALUES (?, NULL, NULL, ?, ?, ?, ?, ?, ?)",
        (
            input_id,
            row["unit_id"],
            RECALL_KIND,
            UNIT_RECALL_CONTEXT,
            json.dumps(content, ensure_ascii=False),
            row["started_at"],
            seconds,
        ),
    )
    return input_id


def _store_grade(conn: sqlite3.Connection, input_id: str, score: float, rating: int, now: datetime) -> None:
    conn.execute(
        "INSERT INTO grade (id, input_id, grader, score, rating, feedback, graded_at) VALUES (?, ?, ?, ?, ?, '', ?)",
        (GRADE_ID_PREFIX + secrets.token_hex(ID_BYTES), input_id, SELF_GRADER, score, rating, now.isoformat()),
    )


def finish(
    conn: sqlite3.Connection, recall_id: str, marked: list[int], text: str | None, seconds: float
) -> RecallResult:
    row = require_recall(conn, recall_id)
    if row["input_id"] is not None:
        raise Conflict(ErrorCode.RECALL_FINISHED, f"recall {recall_id} is finished", "recall_id")
    idea_count = len(stored_idea_units(row))
    if idea_count == 0:
        raise Invalid(ErrorCode.NO_IDEA_UNITS, "the unit has no idea units to mark", "recall_id")
    _check_marked(marked, idea_count)
    score = recall_score(len(marked), idea_count)
    rating = recall_rating(score, thresholds(conn))
    now = clock.now()
    transcript = row["transcript"] if row["transcript_state"] == "done" else None
    content = {
        "mode": row["mode"],
        "marked": sorted(marked),
        "idea_count": idea_count,
        "transcript": transcript,
        "text": text,
    }
    input_id = _store_input(conn, row, content, seconds)
    _store_grade(conn, input_id, score, rating, now)
    conn.execute("UPDATE recall SET input_id = ? WHERE id = ?", (input_id, recall_id))
    next_due = _schedule(conn, row, rating, now)
    return RecallResult(input_id, score, rating, len(marked), idea_count, next_due)


def due_units(conn: sqlite3.Connection, path_id: str, now: datetime) -> list[DueUnit]:
    if not unit_recall_enabled(conn):
        return []
    rows = conn.execute(
        "SELECT s.unit_id, s.due, COALESCE(u.title, s.unit_id) AS title FROM unit_schedule s"
        " LEFT JOIN unit u ON u.id = s.unit_id WHERE s.path_id = ?",
        (path_id,),
    ).fetchall()
    due = [DueUnit(r["unit_id"], r["title"], datetime.fromisoformat(r["due"])) for r in rows]
    return sorted((unit for unit in due if unit.due <= now), key=lambda unit: (unit.due, unit.unit_id))
