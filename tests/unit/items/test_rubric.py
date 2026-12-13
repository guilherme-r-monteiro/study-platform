import pytest

from organon.engine.grade.model import Recipe
from organon.engine.grade.recipes import grade
from organon.errors import Invalid
from organon.items.rubric import level_index, parse_rubric, recipe_answer, recipe_given, rubric_problems

RUBRIC = {
    "criteria": [
        {"id": "layout", "title": "Layout", "weight": 2, "levels": [
            {"score": 0, "description": "Boxes overlap"},
            {"score": 0.5, "description": "Some boxes overlap"},
            {"score": 1, "description": "Clear layout"}]},
        {"id": "labels", "title": "Labels", "weight": 1, "levels": [
            {"score": 0, "description": "No labels"},
            {"score": 1, "description": "Each box has a label"}]},
    ]
}


def test_levels_by_index_give_the_weighted_mean() -> None:
    rubric = parse_rubric(RUBRIC)
    given = recipe_given(rubric, {"layout": 1, "labels": 1}, "levels")
    result = grade(Recipe.rubric, {}, {}, recipe_answer(rubric), given)
    assert result.score == pytest.approx(2 / 3)
    assert [level.level for level in result.criteria] == ["Some boxes overlap", "Each box has a label"]


def test_level_index_finds_the_description() -> None:
    assert level_index(parse_rubric(RUBRIC).criteria[0], "Clear layout") == 2


@pytest.mark.parametrize("levels", [{"layout": 3, "labels": 0}, {"layout": -1, "labels": 0}, {"layout": True, "labels": 0}, {"layout": 1}])
def test_a_bad_level_names_its_field(levels: dict) -> None:
    with pytest.raises(Invalid) as raised:
        recipe_given(parse_rubric(RUBRIC), levels, "levels")
    assert raised.value.field.startswith("levels.")


def test_unknown_criterion_is_refused() -> None:
    with pytest.raises(Invalid) as raised:
        recipe_given(parse_rubric(RUBRIC), {"layout": 0, "labels": 0, "extra": 0}, "levels")
    assert raised.value.field == "levels.extra"


def test_valid_rubric_has_no_problem() -> None:
    assert rubric_problems(RUBRIC, required=True) == []
    assert rubric_problems(None, required=False) == []


@pytest.mark.parametrize(
    "criteria",
    [
        [],
        [{**RUBRIC["criteria"][0], "weight": 0}],
        [{**RUBRIC["criteria"][0], "levels": RUBRIC["criteria"][0]["levels"][:1]}],
        [{**RUBRIC["criteria"][0], "levels": RUBRIC["criteria"][0]["levels"][::-1]}],
        [{**RUBRIC["criteria"][0], "levels": [{"score": 0, "description": "a"}, {"score": 2, "description": "b"}]}],
        [RUBRIC["criteria"][0], RUBRIC["criteria"][0]],
        [{**RUBRIC["criteria"][0], "levels": [{"score": 0, "description": "a"}, {"score": 1, "description": "a"}]}],
    ],
)
def test_bad_rubrics_have_problems(criteria: list) -> None:
    assert rubric_problems({"criteria": criteria}, required=True) != []


def test_missing_rubric_is_a_problem_only_when_required() -> None:
    assert rubric_problems(None, required=True) == [("rubric", "this item type needs a rubric")]
