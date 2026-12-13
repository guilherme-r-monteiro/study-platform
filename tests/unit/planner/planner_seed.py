from dataclasses import replace
from datetime import UTC, date, datetime, time, timedelta
from typing import Any

from organon.engine.scheduler import review
from organon.planner.estimates import EstimateDefaults, estimate_tasks
from organon.planner.model import Estimates, NewItem, NewUnit, PlanInputs, PlannedCard, TaskKind

TODAY = date(2026, 12, 15)
FLASHCARD = "flashcard@1"


def default_estimates() -> Estimates:
    return estimate_tasks({}, [], [], [], EstimateDefaults())


def reviewed_card(ref_id: str, learned: date, retention: float = 0.9) -> PlannedCard:
    state = review(None, 3, datetime.combine(learned, time(12), tzinfo=UTC), retention, None)
    return PlannedCard(ref_id, TaskKind.ITEM_REVIEW, "u1", state, state.due.date(), FLASHCARD)


def cards(count: int) -> list[PlannedCard]:
    return [reviewed_card(f"i{n:03d}", TODAY - timedelta(days=n % 7 + 1)) for n in range(count)]


def every_day(minutes: int, days: int = 60) -> dict[date, int]:
    return {TODAY + timedelta(days=offset): minutes for offset in range(days)}


def plan_inputs(
    items: list[PlannedCard] | None = None,
    new_items: list[NewItem] | None = None,
    new_units: list[NewUnit] | None = None,
    targets: dict[date, int] | None = None,
    **fields: Any,
) -> PlanInputs:
    base = PlanInputs(
        today=TODAY,
        targets=targets or every_day(30),
        actual_minutes_14d=[],
        items=items or [],
        units=[],
        new_units=new_units or [],
        new_items=new_items or [],
        deadline=None,
        retention_set_by_learner=None,
        estimates=default_estimates(),
    )
    return replace(base, **fields)
