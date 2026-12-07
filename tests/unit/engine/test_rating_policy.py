import pytest

from organon.engine.rating_policy import rating_from_grade


@pytest.mark.parametrize(
    ("score", "self_rating", "expected"),
    [(0.0, None, 1), (1.0, None, 3), (0.4, None, 1), (0.7, None, 2), (None, 4, 4), (None, 1, 1)],
)
def test_table(score: float | None, self_rating: int | None, expected: int) -> None:
    assert rating_from_grade(score, self_rating, 0.5, 1.0) == expected


@pytest.mark.parametrize(("score", "self_rating"), [(None, None), (0.5, 3), (None, 5), (None, 0)])
def test_invalid_inputs_raise(score: float | None, self_rating: int | None) -> None:
    with pytest.raises(ValueError):
        rating_from_grade(score, self_rating, 0.5, 1.0)
