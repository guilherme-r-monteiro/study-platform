from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, date, datetime, time
from functools import lru_cache

from organon.engine import scheduler
from organon.engine.scheduler import CardState
from organon.planner.model import (
    SECONDS_PER_MINUTE,
    Estimates,
    NewWorkRate,
    PlannedCard,
    TaskKind,
)

PASS_RATING = 3
FAIL_RATING = 1
MIN_BRANCH_WEIGHT = 0.001
REVIEW_HOUR = time(12)
CACHE_SIZE = 1 << 16


@dataclass(frozen=True)
class Branch:
    card: CardState | None
    seconds: float


def moment(day: date) -> datetime:
    return datetime.combine(day, REVIEW_HOUR, tzinfo=UTC)


@lru_cache(maxsize=CACHE_SIZE)
def next_state(
    card: CardState | None,
    rating: scheduler.ReviewRating,
    day: date,
    retention: float,
    deadline: date | None,
    parameters: tuple[float, ...] | None,
) -> CardState:
    return scheduler.review(card, rating, moment(day), retention, deadline, parameters)


@lru_cache(maxsize=CACHE_SIZE)
def predicted_retention(
    card: CardState | None, day: date, parameters: tuple[float, ...] | None
) -> float:
    if card is None or card.last_review is None:
        return 0.0
    return scheduler.retrievability(card, moment(day), parameters)


def is_first_exposure(card: CardState | None) -> bool:
    return card is None or card.last_review is None


def due_offset(state: CardState, today: date, current: int) -> int:
    return max(current + 1, (state.due.astimezone(UTC).date() - today).days)


def card_seconds(card: PlannedCard, estimates: Estimates) -> float:
    if card.kind == TaskKind.UNIT_RECALL:
        return estimates.recall_min * SECONDS_PER_MINUTE
    return estimates.review_seconds(card.item_type)


def _outcomes(
    branch: Branch,
    day: date,
    retention: float,
    deadline: date | None,
    parameters: tuple[float, ...] | None,
) -> list[tuple[CardState, float]]:
    if is_first_exposure(branch.card):
        return [
            (
                next_state(
                    branch.card, PASS_RATING, day, retention, deadline, parameters
                ),
                1.0,
            )
        ]
    recall = predicted_retention(branch.card, day, parameters)
    return [
        (
            next_state(branch.card, PASS_RATING, day, retention, deadline, parameters),
            recall,
        ),
        (
            next_state(branch.card, FAIL_RATING, day, retention, deadline, parameters),
            1.0 - recall,
        ),
    ]


def simulate(
    cards: list[PlannedCard],
    new_per_day: NewWorkRate,
    retention: float,
    days: int,
    estimates: Estimates,
    today: date,
    deadline: date | None = None,
    parameters: tuple[float, ...] | None = None,
) -> list[float]:
    buckets: list[defaultdict[Branch, float]] = [
        defaultdict(float) for _ in range(days)
    ]
    for card in cards:
        offset = max(0, (card.due - today).days)
        if offset < days:
            buckets[offset][Branch(card.card, card_seconds(card, estimates))] += 1.0
    new_item_seconds = estimates.fallback_review_s
    recall_seconds = estimates.recall_min * SECONDS_PER_MINUTE
    minutes: list[float] = []
    for offset, bucket in enumerate(buckets):
        day = date.fromordinal(today.toordinal() + offset)
        if new_per_day.items:
            first = next_state(None, PASS_RATING, day, retention, deadline, parameters)
            later = due_offset(first, today, offset)
            if later < days:
                buckets[later][Branch(first, new_item_seconds)] += float(
                    new_per_day.items
                )
        if new_per_day.units and offset + 1 < days:
            buckets[offset + 1][Branch(None, recall_seconds)] += float(
                new_per_day.units
            )
        minutes.append(
            sum(branch.seconds * weight for branch, weight in bucket.items())
            / SECONDS_PER_MINUTE
        )
        for branch, weight in bucket.items():
            for state, share in _outcomes(branch, day, retention, deadline, parameters):
                later = due_offset(state, today, offset)
                if weight * share >= MIN_BRANCH_WEIGHT and later < days:
                    buckets[later][Branch(state, branch.seconds)] += weight * share
    return minutes
