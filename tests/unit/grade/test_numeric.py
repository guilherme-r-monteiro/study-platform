import pytest

from organon.engine.grade.model import GradeInputError, Recipe
from organon.engine.grade.recipes import grade

BODY = {"prompt": "Distance?", "unit": "m"}
ANSWER = {"value": 2500, "unit": "m"}


def _grade(value: str, answer: dict | None = None, body: dict | None = None):
    return grade(Recipe.NUMERIC, {}, body or BODY, answer or ANSWER, {"value": value})


def test_converts_km_to_m() -> None:
    result = _grade("2.5 km")
    assert (result.score, result.feedback) == (1.0, "Correct: 2500 m.")


def test_decimal_comma() -> None:
    assert _grade("2,5 km").score == 1.0


@pytest.mark.parametrize(
    ("value", "tolerance", "score"),
    [
        ("2550 m", {"abs": 50}, 1.0),
        ("2,55 km", {"abs": 50}, 1.0),
        ("2551 m", {"abs": 50}, 0.0),
        ("2550 m", {"rel": 0.02}, 1.0),
        ("2551 m", {"rel": 0.02}, 0.0),
        ("2501 m", {}, 0.0),
    ],
)
def test_absolute_and_relative_tolerance(value: str, tolerance: dict, score: float) -> None:
    assert _grade(value, {**ANSWER, "tolerance": tolerance}).score == score


def test_wrong_value_feedback_names_tolerance() -> None:
    result = _grade("2600 m", {**ANSWER, "tolerance": {"abs": 50}})
    assert result.feedback == "Expected 2500 m (±50); you gave 2600 m."


def test_wrong_dimension_gives_typed_feedback() -> None:
    result = _grade("3 kg")
    assert (result.score, result.feedback) == (0.0, "The unit kg cannot convert to m.")


def test_offset_units() -> None:
    answer = {"value": 20, "unit": "degC", "tolerance": {"abs": 0.01}}
    assert _grade("68 degF", answer, {"prompt": "t", "unit": "degC"}).score == 1.0
    assert _grade("68 degF", {"value": 20, "unit": "degC"}, {"prompt": "t", "unit": "degC"}).score == 1.0


def test_value_without_unit_uses_body_unit() -> None:
    assert _grade("2500").score == 1.0
    assert _grade("2.5", body={"prompt": "d", "unit": "km"}).score == 1.0


@pytest.mark.parametrize("value", ["", "abc", "2 blorp", "9**9**9**9 m", "2500 m**99999999", "1e999 m", "1,000,000 m", "2 m + 3"])
def test_unreadable_text(value: str) -> None:
    result = _grade(value)
    assert (result.score, result.feedback) == (0.0, "The answer is not a number with a unit.")


def test_bad_reference_unit_is_an_input_error() -> None:
    with pytest.raises(GradeInputError) as raised:
        _grade("1 m", {"value": 1, "unit": "blorp"})
    assert raised.value.field == "answer.unit"
