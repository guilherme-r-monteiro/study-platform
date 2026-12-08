import subprocess
import sys
import time
from pathlib import Path

import pytest

from organon.engine.grade import symbolic
from organon.engine.grade.model import GradeInputError, Recipe
from organon.engine.grade.recipes import grade

BODY = {"prompt": "Expand.", "variables": ["x"]}
TIMEOUT_FEEDBACK = "The expression is too complex to check."


SLOW_WORKER = """
import json, sys, time
for line in sys.stdin:
    request = json.loads(line)
    if request["method"] == "compare":
        time.sleep(30)
    print(json.dumps({"id": request["id"], "result": {}}), flush=True)
"""
FROM_STDIN = """
from organon.engine.grade.recipes import Recipe, grade
body, answer = {"variables": ["x"]}, {"expression": "x"}
print(grade(Recipe.SYMBOLIC, {}, body, answer, {"expression": "x"}).score)
"""


def _grade(expression: str, reference: str, form: str | None = None):
    answer = {"expression": reference} if form is None else {"expression": reference, "form": form}
    return grade(Recipe.SYMBOLIC, {}, BODY, answer, {"expression": expression})


@pytest.mark.parametrize(
    ("expression", "reference"),
    [
        ("(x+1)^2", "x**2 + 2*x + 1"),
        ("1", "sin(x)**2 + cos(x)**2"),
        ("(x-1)(x+1)", "x**2 - 1"),
        ("x^2 + 2x + 1", "(x+1)**2"),
    ],
)
def test_equivalent_forms(expression: str, reference: str) -> None:
    result = _grade(expression, reference)
    assert (result.score, result.feedback) == (1.0, "Correct.")


def test_not_equivalent() -> None:
    result = _grade("(x-1)^2", "x**2 - 1")
    assert (result.score, result.feedback) == (0.0, "Expected an expression equivalent to x**2 - 1.")


@pytest.mark.parametrize(
    ("expression", "form", "score"),
    [
        ("(x+1)^2", "expanded", 0.0),
        ("x^2 + 2x + 1", "expanded", 1.0),
        ("x^2 + 2x + 1", "factored", 0.0),
        ("(x+1)^2", "factored", 1.0),
        ("(x+1)^2", "any", 1.0),
    ],
)
def test_form_expanded(expression: str, form: str, score: float) -> None:
    assert _grade(expression, "x**2 + 2*x + 1", form).score == score


def test_number_factor_keeps_its_form() -> None:
    assert _grade("2(x+1)", "2*x + 2", "factored").score == 1.0
    assert _grade("2(x+1)", "2*x + 2", "expanded").score == 0.0


@pytest.mark.parametrize(
    "expression",
    [
        "__import__('os')",
        "open('marker', 'w')",
        "x.__class__",
        "().real",
        "x.func(x)",
        "lambda: 1",
        "eval(1)",
        "[x]",
        "x = 1",
        "(x, 1)",
        "x +",
        "x" * 501,
    ],
)
def test_rejects_unsafe_text(expression: str, tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    assert _grade(expression, "x").score == 0.0
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("expression", ["y + 1", "f(x)", "open(x)"])
def test_unknown_symbol_fails(expression: str) -> None:
    assert _grade(expression, "x + 1").score == 0.0


def test_timeout(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    entry = tmp_path / "slow_worker.py"
    entry.write_text(SLOW_WORKER, encoding="utf-8")
    checker = symbolic.Checker(str(entry))
    monkeypatch.setattr(symbolic, "_CHECKER", checker)
    started = time.monotonic()
    result = _grade("x", "x")
    assert (result.score, result.feedback) == (0.0, TIMEOUT_FEEDBACK)
    assert time.monotonic() - started < 3.0
    checker.close()


def test_grades_when_the_caller_runs_from_standard_input() -> None:
    run = subprocess.run([sys.executable, "-"], input=FROM_STDIN, capture_output=True, text=True, timeout=60)
    assert run.stdout.strip() == "1.0", run.stderr


def test_huge_power_times_out() -> None:
    assert _grade("9^9^9^9", "x").feedback == TIMEOUT_FEEDBACK


def test_bad_reference_is_an_input_error() -> None:
    with pytest.raises(GradeInputError) as raised:
        _grade("x", "x +")
    assert raised.value.field == "answer.expression"
