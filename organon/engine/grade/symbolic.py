import re
import threading
from enum import StrEnum
from pathlib import Path

import sympy
from pydantic import JsonValue
from sympy.core.function import AppliedUndef
from sympy.parsing.sympy_parser import (
    convert_xor,
    implicit_multiplication_application,
    parse_expr,
    standard_transformations,
)

from organon.engine.grade.model import (
    GradeInputError,
    GradeResult,
    JsonObject,
    SymbolicAnswer,
    SymbolicBody,
    SymbolicForm,
    SymbolicGiven,
    parse_shape,
)
from organon.plugins.worker_process import WorkerError, WorkerProcess, WorkerTimeout

CHECK_TIMEOUT_S = 2.0
START_TIMEOUT_S = 30.0
WORKER_DIR = Path(__file__).parent
WORKER_ENTRY = "symbolic_worker.py"
MAX_CHARS = 500
BANNED_WORDS = ("__", "import", "lambda", "eval")
ALLOWED_CHARS = re.compile(r"[0-9A-Za-z_\s+\-*/^().,!]+")
ATTRIBUTE_DOT = re.compile(r"\.(?=\s*[A-Za-z_])|(?<![0-9])\.(?![0-9])")
TRANSFORMATIONS = (*standard_transformations, implicit_multiplication_application, convert_xor)
PARSER_NAMES = ("Symbol", "Function", "Integer", "Float", "Rational", "factorial", "factorial2")
MATH_NAMES = (
    "sin", "cos", "tan", "cot", "sec", "csc", "asin", "acos", "atan", "acot", "atan2",
    "sinh", "cosh", "tanh", "asinh", "acosh", "atanh", "exp", "log", "ln", "sqrt", "cbrt", "root",
    "Abs", "pi", "E", "I", "oo",
)
FORMS = {SymbolicForm.EXPANDED: sympy.expand, SymbolicForm.FACTORED: sympy.factor}


class Outcome(StrEnum):
    EQUIVALENT = "equivalent"
    DIFFERENT = "different"
    WRONG_FORM = "wrong_form"
    UNREADABLE = "unreadable"
    UNREADABLE_REFERENCE = "unreadable_reference"
    TOO_COMPLEX = "too_complex"


class UnreadableExpression(Exception):
    pass


def grade_symbolic(params: JsonObject, body: JsonObject, answer: JsonObject, given: JsonObject) -> GradeResult:
    variables = parse_shape(SymbolicBody, body, "body.").variables
    reference = parse_shape(SymbolicAnswer, answer, "answer.")
    typed = parse_shape(SymbolicGiven, given).expression
    request = {"typed": typed, "reference": reference.expression, "variables": list(variables), "form": reference.form.value}
    outcome = _CHECKER.run(request)
    if outcome is Outcome.UNREADABLE_REFERENCE:
        raise GradeInputError("answer.expression", "not a readable expression in the variables")
    if outcome is Outcome.EQUIVALENT:
        return GradeResult(score=1.0, feedback="Correct.")
    return GradeResult(score=0.0, feedback=_feedback(outcome, reference, variables))


def _feedback(outcome: Outcome, reference: SymbolicAnswer, variables: list[str]) -> str:
    messages = {
        Outcome.DIFFERENT: f"Expected an expression equivalent to {reference.expression}.",
        Outcome.WRONG_FORM: f"The expression is equivalent, but it is not in the {reference.form} form.",
        Outcome.UNREADABLE: f"The answer is not a readable expression in {', '.join(variables)}.",
        Outcome.TOO_COMPLEX: "The expression is too complex to check.",
    }
    return messages[outcome]


def compare(typed: str, reference: str, variables: list[str], form: SymbolicForm) -> Outcome:
    try:
        expected = _parse(reference, variables)
    except UnreadableExpression:
        return Outcome.UNREADABLE_REFERENCE
    try:
        offered = _parse(typed, variables)
    except UnreadableExpression:
        return Outcome.UNREADABLE
    if sympy.simplify(offered - expected) != 0 and offered.equals(expected) is not True:
        return Outcome.DIFFERENT
    if form in FORMS and offered != FORMS[form](offered):
        return Outcome.WRONG_FORM
    return Outcome.EQUIVALENT


def _is_safe(text: str) -> bool:
    return (
        len(text) <= MAX_CHARS
        and not any(word in text for word in BANNED_WORDS)
        and ALLOWED_CHARS.fullmatch(text) is not None
        and ATTRIBUTE_DOT.search(text) is None
    )


def _parse(text: str, variables: list[str]) -> sympy.Expr:
    if not _is_safe(text):
        raise UnreadableExpression
    symbols = {name: sympy.Symbol(name) for name in variables}
    namespace = {name: getattr(sympy, name) for name in (*PARSER_NAMES, *MATH_NAMES)}
    try:
        with sympy.core.parameters.distribute(False):
            parsed = parse_expr(
                text,
                local_dict=dict(symbols),
                global_dict={**namespace, "abs": sympy.Abs, "__builtins__": {}},
                transformations=TRANSFORMATIONS,
            )
    except Exception as error:
        raise UnreadableExpression from error
    if not isinstance(parsed, sympy.Expr) or parsed.atoms(AppliedUndef) or parsed.free_symbols - set(symbols.values()):
        raise UnreadableExpression
    return parsed


class Checker:
    def __init__(self, entry: str = WORKER_ENTRY) -> None:
        self._entry = entry
        self._lock = threading.Lock()
        self._worker: WorkerProcess | None = None

    def run(self, request: dict[str, JsonValue]) -> Outcome:
        with self._lock:
            worker = self._started()
            try:
                return Outcome(str(worker.call("compare", request, CHECK_TIMEOUT_S)["outcome"]))
            except (WorkerTimeout, WorkerError):
                self.close()
                return Outcome.TOO_COMPLEX

    def close(self) -> None:
        if self._worker is not None:
            self._worker.close()
            self._worker = None

    def _started(self) -> WorkerProcess:
        if self._worker is None or not self._worker.running:
            worker = WorkerProcess(WORKER_DIR, self._entry)
            worker.call("ping", {}, START_TIMEOUT_S)
            self._worker = worker
        return self._worker


_CHECKER = Checker()
