import pytest

from organon.engine.recall_rating import recall_rating, recall_score


@pytest.mark.parametrize(
    ("score", "rating"), [(0.49, 1), (0.5, 2), (0.74, 2), (0.75, 3), (0.89, 3), (0.9, 4), (1.0, 4)]
)
def test_thresholds(score: float, rating: int) -> None:
    assert recall_rating(score) == rating


def test_score_is_share_and_zero_total_raises() -> None:
    assert recall_score(3, 4) == 0.75
    with pytest.raises(ValueError):
        recall_score(0, 0)
