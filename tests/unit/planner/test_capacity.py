from datetime import timedelta

from organon.planner.capacity import fits, new_minutes, new_work_per_day
from organon.planner.model import NewItem, NewUnit, NewWorkRate
from organon.planner.simulate import simulate
from tests.unit.planner.planner_seed import TODAY, cards, plan_inputs

AVAILABLE = {TODAY + timedelta(days=offset): 20.0 for offset in range(60)}


def test_new_work_keeps_minutes_in_budget() -> None:
    new_items = [NewItem(f"n{n:03d}", "u2", "flashcard@1") for n in range(100)]
    new_units = [NewUnit(f"u{n}", 400, None, 10) for n in range(10)]
    inputs = plan_inputs(items=cards(30), new_items=new_items, new_units=new_units)
    rate = new_work_per_day(inputs, AVAILABLE, 0.9)
    reviews = simulate(inputs.cards, rate, 0.9, 30, inputs.estimates, TODAY)
    extra = new_minutes(inputs, rate)
    assert rate.items > 0
    assert all(minutes + extra <= AVAILABLE[TODAY + timedelta(days=day)] for day, minutes in enumerate(reviews))
    assert not fits(inputs, AVAILABLE, 0.9, NewWorkRate(rate.units, rate.items + 1))
    assert not fits(inputs, AVAILABLE, 0.9, NewWorkRate(rate.units + 1, rate.items))
