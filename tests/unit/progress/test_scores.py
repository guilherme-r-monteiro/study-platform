from datetime import datetime, timedelta, timezone

from organon.progress.queries import AnswerRow
from organon.progress.scores import weekly_scores

BRT = timezone(timedelta(hours=-3))


def _row(started: str, rating: int, number: int = 0) -> AnswerRow:
    return AnswerRow(f"i{started}{number}", "it", "u", datetime.fromisoformat(started), "sure", rating)


def test_iso_weeks_and_rounding() -> None:
    rows = [
        _row("2026-12-07T09:00:00-03:00", 3), _row("2026-12-07T09:01:00-03:00", 1, 1),
        _row("2026-12-14T09:00:00-03:00", 4), _row("2026-12-14T09:01:00-03:00", 3, 1),
        _row("2026-12-21T09:00:00-03:00", 3), _row("2026-12-21T09:01:00-03:00", 3, 1),
        _row("2026-12-21T09:02:00-03:00", 2, 2),
    ]
    assert [(w.week, w.score) for w in weekly_scores(rows, BRT)] == [
        ("2026-W50", 0.5), ("2026-W51", 1.0), ("2026-W52", 0.667)
    ]


def test_local_date_decides_week() -> None:
    rows = [_row("2026-12-13T23:30:00-03:00", 3)]
    assert [w.week for w in weekly_scores(rows, BRT)] == ["2026-W50"]
