from typing import Literal

DEFAULT_FAIL_BELOW = 0.5
DEFAULT_PASS_AT = 1.0

Rating = Literal[1, 2, 3]


def score_to_rating(score: float, fail_below: float = DEFAULT_FAIL_BELOW, pass_at: float = DEFAULT_PASS_AT) -> Rating:
    if not 0.0 <= score <= 1.0:
        raise ValueError(f"score {score} is outside 0 to 1")
    if not 0.0 <= fail_below < pass_at <= 1.0:
        raise ValueError(f"thresholds must satisfy 0 <= fail_below < pass_at <= 1, got {fail_below} and {pass_at}")
    if score < fail_below:
        return 1
    return 2 if score < pass_at else 3
