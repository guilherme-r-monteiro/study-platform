import pytest

from organon.engine.grade.rating import score_to_rating


@pytest.mark.parametrize(
    ("args", "rating"),
    [((0.0,), 1), ((0.49,), 1), ((0.5,), 2), ((0.75,), 2), ((0.99,), 2), ((1.0,), 3), ((0.7, 0.3, 0.7), 3), ((0.29, 0.3, 0.6), 1), ((0.3, 0.3, 0.6), 2)],
)
def test_thresholds(args: tuple[float, ...], rating: int) -> None:
    assert score_to_rating(*args) == rating


@pytest.mark.parametrize("args", [(0.5, 0.6, 0.6), (0.5, 0.7, 0.6), (0.5, -0.1, 0.6), (0.5, 0.5, 1.1)])
def test_invalid_thresholds_raise(args: tuple[float, ...]) -> None:
    with pytest.raises(ValueError):
        score_to_rating(*args)


@pytest.mark.parametrize("score", [-0.1, 1.2])
def test_score_outside_range_raises(score: float) -> None:
    with pytest.raises(ValueError):
        score_to_rating(score)
