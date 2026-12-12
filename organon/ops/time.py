from datetime import date

from pydantic import BaseModel, Field

from organon import clock
from organon.api.registry import OpContext, operation
from organon.errors import ErrorCode, Invalid, NotFound
from organon.ops.study import _active_path, _require_session
from organon.store.paths import path_database
from organon.time import tracker
from organon.time.tracker import ActivityKind

MAX_DETAIL_DAYS = 366


class PostActivityInput(BaseModel):
    subject_id: str
    session_id: str | None = None
    kind: ActivityKind


class PostActivityOutput(BaseModel):
    accepted: bool


class TimeDetailsInput(BaseModel):
    subject_id: str
    path_id: str
    from_day: date = Field(alias="from")
    to_day: date = Field(alias="to")


class DayTimeOut(BaseModel):
    day: date
    target_minutes: int
    actual_minutes: float


class TimeDetailsOutput(BaseModel):
    days: list[DayTimeOut]


@operation("post_activity", who={"web"}, writes=True)
def post_activity(body: PostActivityInput, context: OpContext) -> PostActivityOutput:
    home = context.settings.home
    path_id = _active_path(home, body.subject_id)
    with path_database(home, body.subject_id) as conn:
        conn.execute("BEGIN IMMEDIATE")
        if body.session_id is not None:
            _require_session(conn, body.session_id)
        tracker.record(conn, path_id, body.session_id, body.kind, clock.now())
    return PostActivityOutput(accepted=True)


def _checked_period(body: TimeDetailsInput) -> None:
    span = (body.to_day - body.from_day).days + 1
    if not 1 <= span <= MAX_DETAIL_DAYS:
        message = f"the period must hold 1 to {MAX_DETAIL_DAYS} days"
        raise Invalid(ErrorCode.SCHEMA_VIOLATION, message, "to")


@operation("get_time_details", who={"web", "agent"}, writes=False)
def get_time_details(body: TimeDetailsInput, context: OpContext) -> TimeDetailsOutput:
    _checked_period(body)
    with path_database(context.settings.home, body.subject_id) as conn:
        if conn.execute("SELECT 1 FROM path WHERE id = ?", (body.path_id,)).fetchone() is None:
            raise NotFound(ErrorCode.UNKNOWN_PATH, f"no path {body.path_id}", "path_id")
        days = tracker.details(
            conn, body.path_id, body.from_day, body.to_day, tracker.idle_seconds(conn), clock.now().tzinfo
        )
    return TimeDetailsOutput(
        days=[DayTimeOut(day=d.day, target_minutes=d.target_minutes, actual_minutes=d.actual_minutes) for d in days]
    )
