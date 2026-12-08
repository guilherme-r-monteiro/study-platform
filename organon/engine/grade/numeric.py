import math
import re
from tokenize import TokenError

import pint

from organon.engine.grade.model import (
    GradeInputError,
    GradeResult,
    JsonObject,
    NumericAnswer,
    NumericBody,
    NumericGiven,
    Tolerance,
    parse_shape,
)

UNITS = pint.UnitRegistry()
UNREADABLE = "The answer is not a number with a unit."
ROUNDING_SLACK = 1e-9
DECIMAL_COMMA = re.compile(r"(?<=\d),(?=\d)")
NUMBER_AND_UNIT = re.compile(r"\s*(?P<number>[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)\s*(?P<unit>.*?)\s*")
SMALL_EXPONENT = re.compile(r"(?<=[^\W\d_])\s*(?:\*\*|\^)\s*-?\d(?!\d)")
UNIT_NAMES = re.compile(r"(?:[^\W\d_]|[\s*/()·_%°²³])*")
UNIT_ERRORS = (pint.PintError, ValueError, TypeError, AttributeError, KeyError, AssertionError, SyntaxError, TokenError)


def grade_numeric(params: JsonObject, body: JsonObject, answer: JsonObject, given: JsonObject) -> GradeResult:
    reference = parse_shape(NumericAnswer, answer, "answer.")
    default_unit = parse_shape(NumericBody, body, "body.").unit
    text = parse_shape(NumericGiven, given).value
    target = _authored_unit(reference.unit, "answer.unit")
    _authored_unit(default_unit, "body.unit")
    typed = _read(text, default_unit)
    if typed is None:
        return _wrong(UNREADABLE)
    number, unit_text, unit = typed
    try:
        value = float(UNITS.Quantity(number, unit).to(target).magnitude)
    except pint.PintError:
        return _wrong(f"The unit {unit_text} cannot convert to {reference.unit}.")
    return _compare(value, reference)


def _authored_unit(text: str, field: str) -> pint.Unit:
    try:
        return UNITS.parse_units(text)
    except UNIT_ERRORS as error:
        raise GradeInputError(field, f"unknown unit {text!r}") from error


def _read(text: str, default_unit: str) -> tuple[float, str, pint.Unit] | None:
    match = NUMBER_AND_UNIT.fullmatch(DECIMAL_COMMA.sub(".", text))
    if match is None:
        return None
    number = float(match["number"])
    typed_unit = match["unit"]
    if not math.isfinite(number) or not _is_safe_unit(typed_unit):
        return None
    unit_text = typed_unit or default_unit
    try:
        return number, unit_text, UNITS.parse_units(unit_text)
    except UNIT_ERRORS:
        return None


def _is_safe_unit(text: str) -> bool:
    names = SMALL_EXPONENT.sub("", text)
    return "**" not in names and UNIT_NAMES.fullmatch(names) is not None


def _compare(value: float, reference: NumericAnswer) -> GradeResult:
    if _within(value, reference.value, reference.tolerance):
        return GradeResult(score=1.0, feedback=f"Correct: {_show(value)} {reference.unit}.")
    expected = f"Expected {_show(reference.value)} {reference.unit} (±{_show_tolerance(reference.tolerance)})"
    return _wrong(f"{expected}; you gave {_show(value)} {reference.unit}.")


def _within(value: float, expected: float, tolerance: Tolerance) -> bool:
    difference = abs(value - expected)
    limit = max(tolerance.abs, tolerance.rel * abs(expected))
    at_limit = difference <= limit or math.isclose(difference, limit, rel_tol=ROUNDING_SLACK)
    return at_limit or math.isclose(value, expected, rel_tol=ROUNDING_SLACK)


def _show(value: float) -> str:
    return f"{value:.10g}"


def _show_tolerance(tolerance: Tolerance) -> str:
    absolute = _show(tolerance.abs) if tolerance.abs else ""
    relative = f"{_show(tolerance.rel * 100)}%" if tolerance.rel else ""
    return " or ".join(part for part in (absolute, relative) if part) or "0"


def _wrong(feedback: str) -> GradeResult:
    return GradeResult(score=0.0, feedback=feedback)
