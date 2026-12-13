from datetime import date

from organon.planner.estimates import new_items_minutes, unit_minutes
from organon.planner.model import DeadlineInfo, Estimates, NewWorkRate, PlanInputs
from organon.planner.simulate import simulate

MIN_DAYS_LEFT = 1
NO_NEW_WORK = NewWorkRate(units=0, items=0)


def days_left(deadline: date, today: date) -> int:
    return max((deadline - today).days, MIN_DAYS_LEFT)


def new_work_minutes_per_day(
    inputs: PlanInputs, estimates: Estimates, today: date
) -> float:
    if inputs.deadline is None:
        return 0.0
    total = sum(unit_minutes(unit, estimates) for unit in inputs.new_units)
    return (total + new_items_minutes(len(inputs.new_items), estimates)) / days_left(
        inputs.deadline, today
    )


def need_minutes(
    inputs: PlanInputs, estimates: Estimates, retention: float, today: date
) -> float:
    if inputs.deadline is None:
        return 0.0
    left = days_left(inputs.deadline, today)
    reviews = simulate(
        inputs.cards,
        NO_NEW_WORK,
        retention,
        left,
        estimates,
        today,
        inputs.deadline,
        inputs.parameters,
    )
    return new_work_minutes_per_day(inputs, estimates, today) + sum(reviews) / left


def deadline_info(
    deadline: date, need: float, actual_mean_minutes: float
) -> DeadlineInfo:
    return DeadlineInfo(
        date=deadline,
        need_minutes=need,
        actual_mean_minutes=actual_mean_minutes,
        warning=actual_mean_minutes < need,
    )
