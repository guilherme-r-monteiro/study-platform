from typing import Literal

from organon.engine.grade.rating import score_to_rating

SCORE_WRONG = 0.0
SCORE_CORRECT = 1.0
RATING_WRONG = 1
RATING_CORRECT = 3
MIN_SELF_RATING = 1
MAX_SELF_RATING = 4

GradedRating = Literal[1, 2, 3, 4]


def rating_from_grade(
    score: float | None, self_rating: int | None, fail_below: float, pass_at: float
) -> GradedRating:
    if (score is None) == (self_rating is None):
        raise ValueError("give exactly one of score and self_rating")
    if self_rating is not None:
        return _checked_self_rating(self_rating)
    if score == SCORE_WRONG:
        return RATING_WRONG
    if score == SCORE_CORRECT:
        return RATING_CORRECT
    return score_to_rating(score, fail_below, pass_at)


def _checked_self_rating(self_rating: int) -> GradedRating:
    if not MIN_SELF_RATING <= self_rating <= MAX_SELF_RATING:
        raise ValueError(f"self_rating {self_rating} is outside {MIN_SELF_RATING} to {MAX_SELF_RATING}")
    return self_rating
