import json
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Literal

import fsrs

from organon.errors import Invalid

MIN_RETENTION = 0.80
MAX_RETENTION = 0.95
MIN_CAP_DAYS = 1
FIXED_CARD_ID = 0
FIRST_REVIEW_PLACEHOLDER = datetime(1970, 1, 1, tzinfo=UTC)

ReviewRating = Literal[1, 2, 3, 4]


@dataclass(frozen=True)
class CardState:
    fsrs_json: str
    due: datetime
    stability: float | None
    difficulty: float | None
    reps: int
    lapses: int
    last_review: datetime | None


def review(
    card: CardState | None,
    rating: ReviewRating,
    now: datetime,
    retention: float,
    deadline: date | None,
    parameters: Sequence[float] | None = None,
) -> CardState:
    _check_retention(retention)
    previous = _to_fsrs_card(card)
    was_review_state = previous.state == fsrs.State.Review
    updated, _ = _scheduler(retention, parameters).review_card(
        previous, fsrs.Rating(rating), review_datetime=now.astimezone(UTC)
    )
    due = _cap_to_deadline(updated.due.astimezone(now.tzinfo), now, deadline)
    return CardState(
        fsrs_json=json.dumps(updated.to_dict()),
        due=due,
        stability=updated.stability,
        difficulty=updated.difficulty,
        reps=(card.reps if card else 0) + 1,
        lapses=(card.lapses if card else 0) + (1 if rating == 1 and was_review_state else 0),
        last_review=updated.last_review.astimezone(now.tzinfo) if updated.last_review else None,
    )


def retrievability(card: CardState, at: datetime, parameters: Sequence[float] | None = None) -> float:
    scheduler = _scheduler(MAX_RETENTION, parameters)
    return scheduler.get_card_retrievability(_to_fsrs_card(card), at.astimezone(UTC))


def interval_days(card: CardState) -> float:
    if card.last_review is None:
        return 0.0
    return (card.due - card.last_review) / timedelta(days=1)


def _check_retention(retention: float) -> None:
    if not MIN_RETENTION <= retention <= MAX_RETENTION:
        raise Invalid(
            "retention_out_of_range",
            f"retention {retention} is outside {MIN_RETENTION} to {MAX_RETENTION}",
            "retention",
        )


def _scheduler(retention: float, parameters: Sequence[float] | None) -> fsrs.Scheduler:
    options = {} if parameters is None else {"parameters": tuple(parameters)}
    return fsrs.Scheduler(
        desired_retention=retention,
        learning_steps=(),
        relearning_steps=(),
        enable_fuzzing=False,
        **options,
    )


def _to_fsrs_card(card: CardState | None) -> fsrs.Card:
    if card is None:
        return fsrs.Card(card_id=FIXED_CARD_ID, due=FIRST_REVIEW_PLACEHOLDER)
    return fsrs.Card.from_dict(json.loads(card.fsrs_json))


def _cap_to_deadline(due: datetime, now: datetime, deadline: date | None) -> datetime:
    if deadline is None:
        return due
    cap = timedelta(days=max((deadline - now.date()).days, MIN_CAP_DAYS))
    return now + cap if due - now > cap else due
