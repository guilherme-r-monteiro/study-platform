import pytest

from organon.engine.grade.model import GradeInputError, Recipe
from organon.engine.grade.recipes import grade

BODY = {
    "instructions": "Type the text.",
    "minutes": 10,
    "metrics": [
        {"name": "speed", "label": "Speed", "unit": "wpm", "target": 60, "direction": "higher"},
        {"name": "errors", "label": "Errors", "unit": "count", "target": 2, "direction": "lower"},
    ],
}


def _grade(speed: float, errors: float, body: dict | None = None):
    return grade(Recipe.METRICS, {}, body or BODY, {}, {"values": {"speed": speed, "errors": errors}})


def test_higher_and_lower() -> None:
    result = _grade(62, 3)
    assert result.score == 0.5
    assert result.feedback == "Speed: 62 wpm (target 60 wpm) ✔\nErrors: 3 count (target 2 count) ✘"


def test_at_target_meets() -> None:
    assert _grade(60, 2).score == 1.0


def test_none_met() -> None:
    assert _grade(59, 3).score == 0.0


def test_decimal_values_are_shown_without_trailing_zero() -> None:
    assert _grade(61.5, 1).feedback.splitlines()[0] == "Speed: 61.5 wpm (target 60 wpm) ✔"


def test_missing_metric_names_its_field() -> None:
    with pytest.raises(GradeInputError) as raised:
        grade(Recipe.METRICS, {}, BODY, {}, {"values": {"speed": 62}})
    assert raised.value.field == "values.errors"


def test_unknown_metric_is_ignored() -> None:
    result = grade(Recipe.METRICS, {}, BODY, {}, {"values": {"speed": 62, "errors": 1, "extra": 5}})
    assert result.score == 1.0
