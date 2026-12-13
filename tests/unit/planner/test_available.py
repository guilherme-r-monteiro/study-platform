from datetime import timedelta

from organon.planner.available import available_minutes
from tests.unit.planner.planner_seed import TODAY

PAST = {TODAY - timedelta(days=offset): 30 for offset in range(1, 15)}
FUTURE = {TODAY + timedelta(days=offset): 30 for offset in range(14)}


def test_shortfall_scales_to_actual_mean() -> None:
    available = available_minutes(PAST | FUTURE, [15.0] * 14, TODAY)
    assert available == {day: 15.0 for day in FUTURE}


def test_no_scaling_when_actual_meets_target() -> None:
    available = available_minutes(PAST | FUTURE, [40.0] * 14, TODAY)
    assert available == {day: 30.0 for day in FUTURE}
