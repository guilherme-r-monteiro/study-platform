import json
import sqlite3
from datetime import UTC, datetime
from enum import StrEnum
from typing import Literal

import fsrs
from pydantic import BaseModel

MIN_REVIEWS_KEY = "fsrs.min_reviews"
REFIT_DAYS_KEY = "fsrs.refit_days"
FIT_NOTE_KEY = "fsrs.fit_note"
DEFAULT_MIN_REVIEWS = 1000
DEFAULT_REFIT_DAYS = 30
MILLISECONDS_PER_SECOND = 1000
LOGGED_CONTEXTS = ("review", "test")
AGENT_GRADER = "agent"

ParameterSource = Literal["default", "fitted"]


class FitSource(StrEnum):
    FITTED = "fitted"
    DEFAULT = "default"


class FitReason(StrEnum):
    OPTIMIZER_NOT_INSTALLED = "optimizer_not_installed"
    TOO_FEW_REVIEWS = "too_few_reviews"


class StoredNote(BaseModel):
    reason: FitReason
    review_count: int
    min_reviews: int

FIRST_NON_AGENT_GRADE_SQL = (
    "SELECT i.id, i.item_id, i.started_at, i.seconds, g.rating FROM input i"
    " JOIN grade g ON g.rowid = (SELECT MIN(rowid) FROM grade WHERE input_id = i.id AND grader != ?)"
    " WHERE i.context IN (SELECT value FROM json_each(?)) ORDER BY i.rowid"
)


def default_parameters() -> list[float]:
    return list(fsrs.Scheduler().parameters)


def current_parameters(conn: sqlite3.Connection) -> tuple[list[float], ParameterSource]:
    row = conn.execute("SELECT params_json FROM fsrs_params ORDER BY id DESC LIMIT 1").fetchone()
    if row is None:
        return default_parameters(), "default"
    return [float(value) for value in json.loads(row["params_json"])], "fitted"


def newest_fit(conn: sqlite3.Connection) -> tuple[datetime, int] | None:
    row = conn.execute("SELECT fitted_at, review_count FROM fsrs_params ORDER BY id DESC LIMIT 1").fetchone()
    return None if row is None else (datetime.fromisoformat(row["fitted_at"]), row["review_count"])


def param_value(conn: sqlite3.Connection, key: str, default: int) -> int:
    row = conn.execute("SELECT value_json FROM param WHERE key = ?", (key,)).fetchone()
    return default if row is None else int(json.loads(row["value_json"]))


def min_reviews(conn: sqlite3.Connection) -> int:
    return param_value(conn, MIN_REVIEWS_KEY, DEFAULT_MIN_REVIEWS)


def refit_days(conn: sqlite3.Connection) -> int:
    return param_value(conn, REFIT_DAYS_KEY, DEFAULT_REFIT_DAYS)


def review_count(conn: sqlite3.Connection) -> int:
    return len(review_logs(conn))


def review_logs(conn: sqlite3.Connection) -> list[fsrs.ReviewLog]:
    rows = conn.execute(FIRST_NON_AGENT_GRADE_SQL, (AGENT_GRADER, json.dumps(LOGGED_CONTEXTS))).fetchall()
    card_ids = {item_id: rank for rank, item_id in enumerate(sorted({row["item_id"] for row in rows}))}
    logs = [
        fsrs.ReviewLog(
            card_id=card_ids[row["item_id"]],
            rating=fsrs.Rating(row["rating"]),
            review_datetime=datetime.fromisoformat(row["started_at"]).astimezone(UTC),
            review_duration=round(row["seconds"] * MILLISECONDS_PER_SECOND),
        )
        for row in rows
    ]
    return sorted(logs, key=lambda log: log.review_datetime)


def stored_note(conn: sqlite3.Connection) -> StoredNote | None:
    row = conn.execute("SELECT value_json FROM param WHERE key = ?", (FIT_NOTE_KEY,)).fetchone()
    return None if row is None else StoredNote.model_validate_json(row["value_json"])
