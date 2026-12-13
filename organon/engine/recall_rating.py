from collections.abc import Sequence
from typing import Literal

DEFAULT_THRESHOLDS: tuple[float, float, float] = (0.5, 0.75, 0.9)

RecallRating = Literal[1, 2, 3, 4]


def recall_score(marked: int, total: int) -> float:
    if total <= 0:
        raise ValueError("a recall needs at least one idea unit")
    return marked / total


def recall_rating(score: float, thresholds: Sequence[float] = DEFAULT_THRESHOLDS) -> RecallRating:
    rating = 1 + sum(score >= threshold for threshold in thresholds)
    return min(rating, 4)  # type: ignore[return-value]
