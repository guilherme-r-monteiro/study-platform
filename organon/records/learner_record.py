import sqlite3
from datetime import date, datetime, timedelta

from pydantic import BaseModel

from organon.engine.scheduler import CardState, retrievability
from organon.items.flags import open_flags
from organon.progress.summary import GetProgressOutput, path_progress
from organon.paths import service
from organon.paths.service import TimeTarget
from organon.progress.weak_points import WeakPoint, weak_points
from organon.records.history import HistoryEntry
from organon.records.input_pages import input_page
from organon.time import tracker

STUDY_TIME_DAYS = 28
WEAK_POINT_LIMIT = 20
RETRIEVABILITY_DIGITS = 2
UNIT_SCHEDULE_TABLE = "unit_schedule"
NO_SUBJECT = ""

REVIEW_SQL = """
SELECT s.item_id, s.fsrs_json, s.due, s.stability, s.difficulty, s.reps, s.lapses, s.last_review
FROM item_schedule s JOIN item it ON it.id = s.item_id
WHERE it.path_id = ? AND it.status = 'active' AND s.last_review IS NOT NULL
ORDER BY s.due, s.item_id
"""


class LearnerPath(BaseModel):
    path_id: str
    title: str
    goal: str
    deadline: date | None
    desired_retention: float
    time_target: TimeTarget


class ReviewState(BaseModel):
    item_id: str
    due: str
    stability: float | None
    difficulty: float | None
    reps: int
    lapses: int
    retrievability: float


class UnitState(BaseModel):
    unit_id: str
    due: str
    last_recall: str | None


class StudyDay(BaseModel):
    day: date
    target_minutes: int
    actual_minutes: float


class StudyTime(BaseModel):
    days: list[StudyDay]


class OpenFlag(BaseModel):
    flag_id: str
    item_id: str
    reason: str
    flagged_at: str


class LearnerRecord(BaseModel):
    path: LearnerPath
    inputs: list[HistoryEntry]
    next_cursor: str | None
    progress: GetProgressOutput
    review_states: list[ReviewState]
    unit_states: list[UnitState]
    study_time: StudyTime
    weak_points: list[WeakPoint]
    open_flags: list[OpenFlag]


def _path(conn: sqlite3.Connection, path_id: str) -> LearnerPath:
    detail = service.get_path(conn, NO_SUBJECT, path_id, None, None)
    return LearnerPath(
        path_id=path_id,
        title=detail.title,
        goal=detail.goal,
        deadline=detail.deadline,
        desired_retention=detail.desired_retention,
        time_target=detail.time_target,
    )


def _review_state(row: sqlite3.Row, now: datetime) -> ReviewState:
    card = CardState(
        row["fsrs_json"],
        datetime.fromisoformat(row["due"]),
        row["stability"],
        row["difficulty"],
        row["reps"],
        row["lapses"],
        datetime.fromisoformat(row["last_review"]),
    )
    return ReviewState(
        item_id=row["item_id"],
        due=row["due"],
        stability=row["stability"],
        difficulty=row["difficulty"],
        reps=row["reps"],
        lapses=row["lapses"],
        retrievability=round(retrievability(card, now), RETRIEVABILITY_DIGITS),
    )


def _review_states(conn: sqlite3.Connection, path_id: str, now: datetime) -> list[ReviewState]:
    return [_review_state(row, now) for row in conn.execute(REVIEW_SQL, (path_id,)).fetchall()]


def _has_table(conn: sqlite3.Connection, name: str) -> bool:
    return conn.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (name,)).fetchone() is not None


def _unit_states(conn: sqlite3.Connection, path_id: str) -> list[UnitState]:
    if not _has_table(conn, UNIT_SCHEDULE_TABLE):
        return []
    rows = conn.execute(
        "SELECT unit_id, due, last_recall FROM unit_schedule WHERE path_id = ? ORDER BY due, unit_id", (path_id,)
    ).fetchall()
    return [UnitState(unit_id=row["unit_id"], due=row["due"], last_recall=row["last_recall"]) for row in rows]


def _study_time(conn: sqlite3.Connection, path_id: str, now: datetime) -> StudyTime:
    today = now.date()
    days = tracker.details(
        conn,
        path_id,
        today - timedelta(days=STUDY_TIME_DAYS),
        today - timedelta(days=1),
        tracker.idle_seconds(conn),
        now.tzinfo,
    )
    return StudyTime(
        days=[StudyDay(day=d.day, target_minutes=d.target_minutes, actual_minutes=d.actual_minutes) for d in days]
    )


def _open_flags(conn: sqlite3.Connection, path_id: str) -> list[OpenFlag]:
    return [
        OpenFlag(flag_id=f.flag_id, item_id=f.item_id, reason=f.reason, flagged_at=f.flagged_at)
        for f in open_flags(conn, path_id)
    ]


def learner_record(
    conn: sqlite3.Connection, path_id: str, now: datetime, limit: int, cursor: str | None
) -> LearnerRecord:
    page = input_page(conn, path_id, None, limit, cursor)
    return LearnerRecord(
        path=_path(conn, path_id),
        inputs=page.inputs,
        next_cursor=page.next_cursor,
        progress=path_progress(conn, path_id, now),
        review_states=_review_states(conn, path_id, now),
        unit_states=_unit_states(conn, path_id),
        study_time=_study_time(conn, path_id, now),
        weak_points=weak_points(conn, path_id, None, WEAK_POINT_LIMIT),
        open_flags=_open_flags(conn, path_id),
    )
