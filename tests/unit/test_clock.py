from datetime import datetime, timedelta, timezone

from organon import clock


def test_fixed_clock_is_used() -> None:
    fixed = datetime(2026, 12, 7, 8, 0, tzinfo=timezone(timedelta(hours=-3)))
    clock.set_fixed(fixed)
    assert clock.now() == fixed
    clock.reset()
    assert clock.now() != fixed
    assert clock.now().tzinfo is not None
