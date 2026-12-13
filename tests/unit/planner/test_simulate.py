from statistics import mean

from organon.planner.model import NewWorkRate
from organon.planner.simulate import simulate
from tests.unit.planner.planner_seed import TODAY, cards, default_estimates

NONE = NewWorkRate(0, 0)


def test_same_input_same_output() -> None:
    fixture = cards(20)
    first = simulate(fixture, NewWorkRate(1, 5), 0.9, 60, default_estimates(), TODAY)
    assert first == simulate(fixture, NewWorkRate(1, 5), 0.9, 60, default_estimates(), TODAY)
    assert len(first) == 60


def test_higher_retention_needs_more_minutes() -> None:
    fixture = cards(200)
    low = mean(simulate(fixture, NONE, 0.80, 60, default_estimates(), TODAY))
    high = mean(simulate(fixture, NONE, 0.95, 60, default_estimates(), TODAY))
    assert high > low
