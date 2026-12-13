from collections import defaultdict
from collections.abc import Iterator, Sequence
from datetime import date, datetime, tzinfo

DEFAULT_IDLE_SECONDS = 120


def _gaps(beats: Sequence[datetime], idle_seconds: int) -> Iterator[tuple[datetime, float]]:
    ordered = sorted(beats)
    for earlier, later in zip(ordered, ordered[1:], strict=False):
        gap = (later - earlier).total_seconds()
        if gap < idle_seconds:
            yield later, gap


def active_seconds(beats: Sequence[datetime], idle_seconds: int = DEFAULT_IDLE_SECONDS) -> float:
    return sum(gap for _later, gap in _gaps(beats, idle_seconds))


def seconds_per_day(beats: Sequence[datetime], idle_seconds: int, tz: tzinfo) -> dict[date, float]:
    per_day: dict[date, float] = defaultdict(float)
    for later, gap in _gaps(beats, idle_seconds):
        per_day[later.astimezone(tz).date()] += gap
    return dict(per_day)
