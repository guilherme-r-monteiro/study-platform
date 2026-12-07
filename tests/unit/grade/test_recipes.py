import json
from pathlib import Path

import pytest

from organon.engine.grade.model import GradeInputError, Recipe
from organon.engine.grade.recipes import grade

FIXTURES = Path(__file__).parent / "fixtures"
SCORE_TOLERANCE = 0.001


def fixture_cases() -> list[pytest.param]:
    return [
        pytest.param(Recipe(path.stem), case, id=f"{path.stem}-{index}")
        for path in sorted(FIXTURES.glob("*.json"))
        for index, case in enumerate(json.loads(path.read_text(encoding="utf-8")))
    ]


@pytest.mark.parametrize(("recipe", "case"), fixture_cases())
def test_fixture_table(recipe: Recipe, case: dict) -> None:
    result = grade(recipe, case["params"], case["body"], case["answer"], case["given"])
    assert abs(result.score - case["score"]) <= SCORE_TOLERANCE
    assert case["feedback_contains"] in result.feedback


def test_every_recipe_has_a_fixture_file_with_four_cases() -> None:
    for recipe in Recipe:
        cases = json.loads((FIXTURES / f"{recipe.value}.json").read_text(encoding="utf-8"))
        assert len(cases) >= 4, recipe


def test_text_ignores_accents_by_default() -> None:
    assert grade(Recipe.text, {}, {}, {"accepted": ["Mancha"]}, {"text": "mánchá "}).score == 1.0


def test_tests_recipe_hides_hidden_messages() -> None:
    answer = {"tests": [{"name": "t1", "hidden": False}, {"name": "t2", "hidden": True}]}
    result = {"tests": [{"name": "t1", "passed": True, "message": ""}, {"name": "t2", "passed": False, "message": "secret detail"}]}
    feedback = grade(Recipe.tests, {}, {}, answer, {"result": result}).feedback
    assert "secret detail" not in feedback
    assert "t2" not in feedback
    assert "Hidden tests failed: 1." in feedback


def test_rubric_weights() -> None:
    levels = [{"level": "good", "points": 2}, {"level": "weak", "points": 1}]
    answer = {"criteria": [{"id": "c1", "weight": 2, "levels": levels}, {"id": "c2", "weight": 1, "levels": levels}]}
    result = grade(Recipe.rubric, {}, {}, answer, {"levels": {"c1": "good", "c2": "weak"}})
    assert result.score == pytest.approx(0.8333, abs=SCORE_TOLERANCE)
    assert [(item.criterion, item.level, item.points, item.max_points) for item in result.criteria or []] == [
        ("c1", "good", 2, 2),
        ("c2", "weak", 1, 2),
    ]


def test_steps_lists_each_step_score() -> None:
    step = {"weight": 1, "recipe": "exact", "params": {}, "answer": {"value": 1}}
    result = grade(Recipe.steps, {}, {}, {"steps": [step, step]}, {"steps": [{"value": 1}, {"value": 2}]})
    assert [(item.step, item.score) for item in result.steps or []] == [(1, 1.0), (2, 0.0)]


def test_given_of_wrong_shape_raises() -> None:
    with pytest.raises(GradeInputError) as raised:
        grade(Recipe.choice, {}, {}, {"correct": [0]}, {"text": "a"})
    assert raised.value.field == "selected"


def test_nested_step_error_names_the_step() -> None:
    step = {"weight": 1, "recipe": "choice", "params": {}, "answer": {"correct": [0]}}
    with pytest.raises(GradeInputError) as raised:
        grade(Recipe.steps, {}, {}, {"steps": [step]}, {"steps": [{"text": "a"}]})
    assert raised.value.field == "steps[1].selected"


def test_unknown_rubric_level_raises() -> None:
    answer = {"criteria": [{"id": "c1", "weight": 1, "levels": [{"level": "good", "points": 1}]}]}
    with pytest.raises(GradeInputError) as raised:
        grade(Recipe.rubric, {}, {}, answer, {"levels": {"c1": "great"}})
    assert raised.value.field == "levels.c1"


def test_self_rating_out_of_range_raises() -> None:
    with pytest.raises(GradeInputError) as raised:
        grade(Recipe.self, {}, {}, {}, {"rating": 5})
    assert raised.value.field == "rating"


def test_score_stays_inside_zero_to_one() -> None:
    step = {"weight": 0.1, "recipe": "exact", "params": {}, "answer": {"value": 1}}
    result = grade(Recipe.steps, {}, {}, {"steps": [step] * 10}, {"steps": [{"value": 1}] * 10})
    assert 0.0 <= result.score <= 1.0
