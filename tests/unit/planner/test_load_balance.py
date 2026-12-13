from datetime import timedelta

from organon.planner.fill import least_loaded_day
from tests.unit.planner.planner_seed import TODAY

DAYS = [TODAY + timedelta(days=offset) for offset in range(3)]
AVAILABLE = dict.fromkeys(DAYS, 10.0)


def test_due_date_goes_to_least_loaded_day_in_fuzz_range() -> None:
    load = dict(zip(DAYS, [9.0, 2.0, 6.0], strict=True))
    assert least_loaded_day(DAYS, load, AVAILABLE) == DAYS[1]


def test_tie_goes_to_earliest_day() -> None:
    load = dict.fromkeys(DAYS, 4.0)
    assert least_loaded_day(DAYS, load, AVAILABLE) == DAYS[0]
