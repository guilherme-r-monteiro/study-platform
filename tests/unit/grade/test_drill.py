import json
from pathlib import Path

import pytest

from organon.engine.grade.model import GradeInputError, Recipe
from organon.engine.grade.recipes import grade

BODY = {"time_limit_ms": 4000}
ANSWER = {"labels": {"m": "lugar", "h": "persona", "l": "lugar"}}
BUILTIN = Path(__file__).resolve().parents[3] / "plugins" / "builtin"


def _given(*items: tuple[str, str | None, int]) -> dict:
    return {"responses": [{"stimulus_id": s, "category": c, "response_ms": ms} for s, c, ms in items]}


def test_slow_answer_is_wrong() -> None:
    result = grade(Recipe.DRILL, {}, BODY, ANSWER, _given(("m", "lugar", 4001), ("h", "persona", 100), ("l", "lugar", 100)))
    assert result.score == pytest.approx(2 / 3)
    assert "Wrong or too slow: m." in result.feedback


def test_answer_at_the_limit_is_right() -> None:
    result = grade(Recipe.DRILL, {}, BODY, ANSWER, _given(("m", "lugar", 4000), ("h", "persona", 0), ("l", "lugar", 1)))
    assert result.score == 1.0


def test_null_category_is_wrong() -> None:
    result = grade(Recipe.DRILL, {}, BODY, ANSWER, _given(("m", None, 4000), ("h", "persona", 100), ("l", "lugar", 100)))
    assert result.score == pytest.approx(2 / 3)


def test_unanswered_stimulus_is_wrong() -> None:
    assert grade(Recipe.DRILL, {}, BODY, ANSWER, _given(("m", "lugar", 100))).score == pytest.approx(1 / 3)


def test_feedback_gives_mean_time_of_correct_answers() -> None:
    result = grade(Recipe.DRILL, {}, BODY, ANSWER, _given(("m", "lugar", 1000), ("h", "persona", 2000), ("l", "persona", 100)))
    assert "Mean time of the correct answers: 1500 ms." in result.feedback


def test_negative_response_time_is_refused() -> None:
    with pytest.raises(GradeInputError):
        grade(Recipe.DRILL, {}, BODY, ANSWER, _given(("m", "lugar", -1)))


def test_steps_item_scores_carry_step_ids() -> None:
    case = json.loads((BUILTIN / "steps" / "fixtures" / "grade" / "one-of-three-wrong.json").read_text(encoding="utf-8"))
    result = grade(Recipe.STEPS_ITEM, {}, case["body"], case["answer"], case["input"])
    assert [(step.step_id, step.score) for step in result.steps] == [("a", 1.0), ("b", 1.0), ("c", 0.0)]
