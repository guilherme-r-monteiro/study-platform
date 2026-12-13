from datetime import date

from pydantic import BaseModel, JsonValue

from organon import clock
from organon.api.registry import OpContext, operation
from organon.planner.model import DeadlineInfo, ParamNote, PlanDay, PlannedTask
from organon.planner.service import build_roadmap
from organon.plugins.core import require_path
from organon.store.paths import path_database

MINUTE_DIGITS = 1
ROUNDED_REASON_KEYS = ("estimate_minutes",)


class GetRoadmapInput(BaseModel):
    subject_id: str
    path_id: str


class TaskOut(BaseModel):
    task_kind: str
    ref_id: str
    unit_id: str
    minutes: float
    reason: dict[str, JsonValue]


class DayOut(BaseModel):
    day: date
    available_minutes: float
    planned_minutes: float
    tasks: list[TaskOut]


class DeadlineOut(BaseModel):
    date: date
    need_minutes: float
    actual_mean_minutes: float
    warning: bool


class ParamNoteOut(BaseModel):
    reason: str
    review_count: int
    install_command: str


class GetRoadmapOutput(BaseModel):
    computed_at: str
    retention: float
    extra_minutes_next_retention: float | None
    days: list[DayOut]
    deadline: DeadlineOut | None
    param_note: ParamNoteOut | None


def _minutes(value: float) -> float:
    return round(value, MINUTE_DIGITS)


def _reason(reason: dict[str, JsonValue]) -> dict[str, JsonValue]:
    return {
        key: _minutes(value)
        if key in ROUNDED_REASON_KEYS and isinstance(value, float)
        else value
        for key, value in reason.items()
    }


def _task(task: PlannedTask) -> TaskOut:
    return TaskOut(
        task_kind=task.task_kind.value,
        ref_id=task.ref_id,
        unit_id=task.unit_id,
        minutes=_minutes(task.minutes),
        reason=_reason(task.reason),
    )


def _day(day: PlanDay) -> DayOut:
    return DayOut(
        day=day.day,
        available_minutes=_minutes(day.available_minutes),
        planned_minutes=_minutes(day.planned_minutes),
        tasks=[_task(task) for task in day.tasks],
    )


def _deadline(info: DeadlineInfo | None) -> DeadlineOut | None:
    if info is None:
        return None
    return DeadlineOut(
        date=info.date,
        need_minutes=_minutes(info.need_minutes),
        actual_mean_minutes=_minutes(info.actual_mean_minutes),
        warning=info.warning,
    )


def _note(note: ParamNote | None) -> ParamNoteOut | None:
    if note is None:
        return None
    return ParamNoteOut(
        reason=note.reason,
        review_count=note.review_count,
        install_command=note.install_command,
    )


@operation("get_roadmap", who={"web", "agent"}, writes=True)
def get_roadmap(body: GetRoadmapInput, context: OpContext) -> GetRoadmapOutput:
    now = clock.now()
    with path_database(context.settings.home, body.subject_id) as conn:
        require_path(conn, body.path_id)
        roadmap = build_roadmap(
            conn, body.path_id, now, context.settings.fsrs_min_reviews
        )
    extra = roadmap.extra_minutes_next_retention
    return GetRoadmapOutput(
        computed_at=now.isoformat(),
        retention=roadmap.retention,
        extra_minutes_next_retention=None if extra is None else _minutes(extra),
        days=[_day(day) for day in roadmap.days],
        deadline=_deadline(roadmap.deadline),
        param_note=_note(roadmap.param_note),
    )
