from datetime import date

from organon.time.targets import TimeTargetRow, target_minutes

WEEKDAYS = range(7)


def _week(valid_from: str, minutes: int) -> list[TimeTargetRow]:
    return [TimeTargetRow(date.fromisoformat(valid_from), weekday, minutes) for weekday in WEEKDAYS]


def test_latest_valid_row_wins() -> None:
    rows = _week("2026-12-01", 30) + _week("2026-12-10", 45)
    assert target_minutes(rows, date(2026, 12, 9)) == 30
    assert target_minutes(rows, date(2026, 12, 10)) == 45


def test_no_valid_row_gives_zero() -> None:
    assert target_minutes(_week("2026-12-10", 45), date(2026, 12, 9)) == 0
    assert target_minutes([], date(2026, 12, 9)) == 0


def test_minutes_follow_the_weekday() -> None:
    rows = [TimeTargetRow(date(2026, 12, 1), weekday, weekday * 10) for weekday in WEEKDAYS]
    assert target_minutes(rows, date(2026, 12, 9)) == 20
