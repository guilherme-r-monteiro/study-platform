from organon.engine.grade.model import Recipe
from organon.engine.grade.recipes import grade
from organon.engine.rating_policy import rating_from_grade
from organon.items.code_exercise import code_exercise_problems, visible_answer

FAIL_BELOW = 0.5
PASS_AT = 1.0
EXPECTED_SCORE = 0.667
SCORE_TOLERANCE = 0.001
TESTS = [
    {"name": "empty list", "code": "assert total([]) == 0", "hidden": False},
    {"name": "three numbers", "code": "assert total([1, 2, 3]) == 6", "hidden": False},
    {"name": "negative numbers", "code": "assert total([-1, 1]) == 0", "hidden": True},
]


def outcome(name: str, passed: bool, message: str = "") -> dict:
    return {"name": name, "passed": passed, "message": message}


def run_of(*outcomes: dict) -> dict:
    return {"result": {"tests": list(outcomes), "stdout": "", "stderr": "", "timed_out": False, "memory_exceeded": False}}


def test_score_is_share_of_passed_tests() -> None:
    given = run_of(outcome("empty list", True), outcome("three numbers", True), outcome("negative numbers", False, "boom"))
    result = grade(Recipe.tests, {}, {}, {"tests": TESTS}, given)
    assert abs(result.score - EXPECTED_SCORE) <= SCORE_TOLERANCE
    assert rating_from_grade(result.score, None, FAIL_BELOW, PASS_AT) == 2


def test_feedback_has_hidden_count() -> None:
    given = run_of(outcome("empty list", True), outcome("three numbers", True), outcome("negative numbers", True))
    feedback = grade(Recipe.tests, {}, {}, {"tests": TESTS}, given).feedback
    assert feedback.splitlines()[-1] == "Hidden tests: 1 of 1 passed."


def test_feedback_lists_each_visible_test_with_its_message() -> None:
    given = run_of(outcome("empty list", True), outcome("three numbers", False, "wrong sum"), outcome("negative numbers", False, "secret"))
    feedback = grade(Recipe.tests, {}, {}, {"tests": TESTS}, given).feedback
    assert "empty list" in feedback
    assert "three numbers: wrong sum" in feedback
    assert "secret" not in feedback
    assert "negative numbers" not in feedback
    assert feedback.splitlines()[-1] == "Hidden tests: 0 of 1 passed."


def test_feedback_without_hidden_tests_has_no_hidden_line() -> None:
    given = run_of(outcome("empty list", True), outcome("three numbers", True))
    feedback = grade(Recipe.tests, {}, {}, {"tests": TESTS[:2]}, given).feedback
    assert "Hidden tests" not in feedback


def test_visible_answer_drops_hidden_tests() -> None:
    answer = {"tests": TESTS, "limits": {"time_ms": 3000, "memory_mb": 128}}
    assert visible_answer(answer) == {"tests": TESTS[:2]}


def test_entry_must_be_a_starter_file_and_test_names_unique() -> None:
    body = {"prompt": "p", "language": "python", "starter_files": {"solution.py": ""}, "entry": "solution.py"}
    answer = {"tests": TESTS, "limits": {"time_ms": 3000, "memory_mb": 128}}
    assert code_exercise_problems(body, answer) == []
    assert code_exercise_problems({**body, "entry": "other.py"}, answer) == [("body.entry", "entry must be a key of starter_files")]
    twice = {"tests": [TESTS[0], TESTS[0]], "limits": answer["limits"]}
    assert code_exercise_problems(body, twice) == [("answer.tests", "test names must be unique")]
