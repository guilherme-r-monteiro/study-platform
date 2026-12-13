from datetime import timedelta

from organon.planner.deadline import deadline_info, need_minutes
from organon.planner.model import NewUnit
from tests.unit.planner.planner_seed import TODAY, default_estimates, plan_inputs


def test_need_minutes() -> None:
    units = [NewUnit(f"u{n}", 2000, None, 0) for n in range(30)]
    inputs = plan_inputs(new_units=units, deadline=TODAY + timedelta(days=60))
    assert need_minutes(inputs, default_estimates(), 0.9, TODAY) == 5.0


def test_warning_when_actual_below_need() -> None:
    assert deadline_info(TODAY, 5.0, 2.0).warning is True
    assert deadline_info(TODAY, 5.0, 6.0).warning is False
