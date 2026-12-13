from bisect import bisect_left
from collections.abc import Callable
from datetime import date, timedelta
from statistics import mean

from organon.planner.estimates import new_items_minutes, unit_minutes
from organon.planner.model import NewWorkRate, PlanInputs
from organon.planner.simulate import simulate

CAPACITY_DAYS = 30
MAX_UNITS_PER_DAY = 5
MAX_ITEMS_PER_DAY = 50


def new_minutes(inputs: PlanInputs, rate: NewWorkRate) -> float:
    unit_mean = (
        mean(unit_minutes(unit, inputs.estimates) for unit in inputs.new_units)
        if inputs.new_units
        else 0.0
    )
    return rate.units * unit_mean + new_items_minutes(rate.items, inputs.estimates)


def fits(
    inputs: PlanInputs,
    available: dict[date, float],
    retention: float,
    rate: NewWorkRate,
) -> bool:
    reviews = simulate(
        inputs.cards,
        rate,
        retention,
        CAPACITY_DAYS,
        inputs.estimates,
        inputs.today,
        inputs.deadline,
        inputs.parameters,
    )
    extra = new_minutes(inputs, rate)
    return all(
        minutes + extra <= available.get(inputs.today + timedelta(days=offset), 0.0)
        for offset, minutes in enumerate(reviews)
    )


def _largest(limit: int, fitting: Callable[[int], bool]) -> int:
    breaks = bisect_left(range(limit + 1), True, key=lambda count: not fitting(count))
    return max(breaks - 1, 0)


def new_work_per_day(
    inputs: PlanInputs, available: dict[date, float], retention: float
) -> NewWorkRate:
    item_limit = min(MAX_ITEMS_PER_DAY, len(inputs.new_items))
    unit_limit = min(MAX_UNITS_PER_DAY, len(inputs.new_units))
    items = _largest(
        item_limit,
        lambda count: fits(inputs, available, retention, NewWorkRate(0, count)),
    )
    units = _largest(
        unit_limit,
        lambda count: fits(inputs, available, retention, NewWorkRate(count, items)),
    )
    return NewWorkRate(units=units, items=items)
