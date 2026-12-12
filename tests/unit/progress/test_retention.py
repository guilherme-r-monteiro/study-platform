from datetime import datetime, timedelta

from organon.engine.scheduler import CardState, review
from organon.progress.retention import mean_retention

NOW = datetime.fromisoformat("2026-12-07T09:00:00-03:00")
RETENTION = 0.9


def _reviewed(rating: int) -> CardState:
    return review(None, rating, NOW, RETENTION, None)


def _new() -> CardState:
    return CardState("{}", NOW, None, None, 0, 0, None)


def test_mean_over_reviewed_items_only() -> None:
    at = NOW + timedelta(days=1)
    assert mean_retention([_reviewed(3), _new()], at) == mean_retention([_reviewed(3)], at)
    assert mean_retention([_new()], at) is None
    assert mean_retention([], at) is None


def test_deadline_value_not_above_today() -> None:
    cards = [_reviewed(3), _reviewed(4)]
    today = mean_retention(cards, NOW + timedelta(days=1))
    later = mean_retention(cards, NOW + timedelta(days=30))
    assert today is not None and later is not None and later <= today
