from datetime import UTC, datetime, timedelta, timezone

from organon.time.active import active_seconds, seconds_per_day

START = datetime(2026, 12, 1, 19, 0, tzinfo=UTC)


def _beats(*offsets: int) -> list[datetime]:
    return [START + timedelta(seconds=offset) for offset in offsets]


def test_gaps_below_idle_count() -> None:
    assert active_seconds(_beats(0, 30, 60)) == 60


def test_gap_at_or_over_idle_adds_nothing() -> None:
    assert active_seconds(_beats(0, 30, 150, 180)) == 60


def test_gap_counts_on_day_of_later_beat() -> None:
    zone = timezone(timedelta(hours=-3))
    beats = [datetime(2026, 12, 1, 23, 59, 45, tzinfo=zone), datetime(2026, 12, 2, 0, 0, 15, tzinfo=zone)]
    assert seconds_per_day(beats, 120, zone) == {datetime(2026, 12, 2).date(): 30}


def test_no_beats_or_one_beat_give_zero() -> None:
    assert active_seconds([]) == 0
    assert active_seconds(_beats(0)) == 0


def test_unsorted_beats_are_ordered_first() -> None:
    assert active_seconds(_beats(60, 0, 30)) == 60
