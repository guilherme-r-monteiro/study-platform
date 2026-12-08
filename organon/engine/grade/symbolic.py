import os
import re
import signal
import threading
from concurrent.futures import ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool
from enum import StrEnum
from multiprocessing import get_context

import sympy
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

CHECK_TIMEOUT_S = 2.0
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
    outcome = _CHECKER.run(typed, reference.expression, variables, reference.form)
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


def _worker_pid() -> int:
    return os.getpid()


class _Checker:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._pool: ProcessPoolExecutor | None = None

    def run(self, typed: str, reference: str, variables: list[str], form: SymbolicForm) -> Outcome:
        with self._lock:
            pool = self._pool or ProcessPoolExecutor(max_workers=1, mp_context=get_context("spawn"))
            self._pool = pool
            worker = self._start(pool)
            try:
                future = pool.submit(compare, typed, reference, variables, form)
                return future.result(timeout=CHECK_TIMEOUT_S)
            except TimeoutError:
                os.kill(worker, signal.SIGTERM)
                self._discard()
            except (BrokenProcessPool, RecursionError, MemoryError):
                self._discard()
            return Outcome.TOO_COMPLEX

    def _start(self, pool: ProcessPoolExecutor) -> int:
        try:
            return pool.submit(_worker_pid).result()
        except BrokenProcessPool:
            self._discard()
            raise

    def _discard(self) -> None:
        if self._pool is not None:
            self._pool.shutdown(wait=True, cancel_futures=True)
            self._pool = None


_CHECKER = _Checker()
