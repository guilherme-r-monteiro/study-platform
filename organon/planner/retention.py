from datetime import date
from statistics import mean

from organon.engine.scheduler import MAX_RETENTION, MIN_RETENTION
from organon.planner.model import NewWorkRate, PlanInputs, RetentionChoice
from organon.planner.simulate import simulate

RETENTION_STEP = 0.01
RETENTION_DIGITS = 2
NO_NEW_WORK = NewWorkRate(units=0, items=0)


def retention_values() -> list[float]:
    steps = round((MAX_RETENTION - MIN_RETENTION) / RETENTION_STEP)
    return [
        round(MIN_RETENTION + step * RETENTION_STEP, RETENTION_DIGITS)
        for step in range(steps + 1)
    ]


def mean_review_minutes(inputs: PlanInputs, retention: float) -> float:
    minutes = simulate(
        inputs.cards,
        NO_NEW_WORK,
        retention,
        inputs.horizon_days,
        inputs.estimates,
        inputs.today,
        inputs.deadline,
        inputs.parameters,
    )
    return mean(minutes) if minutes else 0.0


def _extra(inputs: PlanInputs, retention: float) -> float | None:
    if retention >= MAX_RETENTION:
        return None
    higher = round(retention + RETENTION_STEP, RETENTION_DIGITS)
    return mean_review_minutes(inputs, higher) - mean_review_minutes(inputs, retention)


def _highest_fitting(inputs: PlanInputs, budget: float) -> float:
    for retention in reversed(retention_values()):
        if mean_review_minutes(inputs, retention) <= budget:
            return retention
    return MIN_RETENTION


def choose_retention(
    inputs: PlanInputs, available: dict[date, float], new_minutes_per_day: float
) -> RetentionChoice:
    if inputs.retention_set_by_learner is not None:
        chosen = inputs.retention_set_by_learner
    else:
        budget = (mean(available.values()) if available else 0.0) - new_minutes_per_day
        chosen = _highest_fitting(inputs, budget)
    return RetentionChoice(
        retention=chosen, extra_minutes_next_retention=_extra(inputs, chosen)
    )
