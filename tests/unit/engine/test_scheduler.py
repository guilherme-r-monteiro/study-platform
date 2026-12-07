import json
from datetime import UTC, date, datetime, timedelta, timezone

import fsrs
import pytest

from organon.engine.scheduler import CardState, interval_days, retrievability, review
from organon.errors import Invalid

NOW = datetime(2026, 12, 7, 8, 0, tzinfo=timezone(timedelta(hours=-3)))
RETENTION = 0.90


def history(ratings: list[int], retention: float = RETENTION) -> CardState:
    card, now = None, NOW
    for rating in ratings:
        card = review(card, rating, now, retention, None)
        now = card.due
    assert card is not None
    return card


def test_three_good_reviews_give_growing_intervals() -> None:
    card, now, intervals = None, NOW, []
    for _ in range(3):
        card = review(card, 3, now, RETENTION, None)
        intervals.append(interval_days(card))
        now = card.due
    assert intervals[0] >= 1
    assert intervals[0] < intervals[1] < intervals[2]


def test_again_gives_shorter_interval_and_a_lapse() -> None:
    before = history([3, 3])
    after = review(before, 1, before.due, RETENTION, None)
    assert interval_days(after) < interval_days(before)
    assert after.lapses == 1
    assert after.reps == 3


def test_higher_retention_gives_shorter_interval() -> None:
    assert interval_days(history([3, 3, 3], 0.95)) < interval_days(history([3, 3, 3], 0.80))


@pytest.mark.parametrize("retention", [0.79, 0.96])
def test_retention_out_of_range_is_rejected(retention: float) -> None:
    with pytest.raises(Invalid) as raised:
        review(None, 3, NOW, retention, None)
    assert raised.value.code == "retention_out_of_range"


def test_deadline_caps_interval() -> None:
    card = history([3, 3, 3, 3])
    assert interval_days(card) > 5
    capped = review(card, 3, card.due, RETENTION, card.due.date() + timedelta(days=5))
    assert capped.due == card.due + timedelta(days=5)


def test_deadline_today_gives_one_day() -> None:
    card = review(None, 3, NOW, RETENTION, NOW.date())
    assert card.due == NOW + timedelta(days=1)


def test_deterministic() -> None:
    assert review(None, 3, NOW, RETENTION, None) == review(None, 3, NOW, RETENTION, None)


def test_offset_kept() -> None:
    card = review(None, 3, NOW, RETENTION, None)
    assert card.due.utcoffset() == NOW.utcoffset()


def test_state_round_trip() -> None:
    card = history([3, 3])
    loaded = fsrs.Card.from_dict(json.loads(card.fsrs_json))
    assert loaded.due == card.due
    assert loaded.stability == card.stability


def test_retrievability_falls_with_time() -> None:
    card = history([3, 3])
    at_due = retrievability(card, card.due)
    assert retrievability(card, card.last_review + timedelta(days=1)) > at_due
    assert abs(at_due - RETENTION) <= 0.02


def test_far_deadline_leaves_due_untouched() -> None:
    assert review(None, 3, NOW, RETENTION, date(2030, 1, 1)).due == review(None, 3, NOW, RETENTION, None).due
