import ast
import math
import operator
import random
import re
from collections.abc import Callable
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictFloat, StrictInt, StrictStr, ValidationError, model_validator

PARAM_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
PLACEHOLDER = re.compile(r"\{\{\s*(=?)\s*(.*?)\s*\}\}")
RETRY_SEEDS = 9
MAX_EXPONENT = 64
STEP_SLACK = 1e-9
VALUE_DECIMALS = 10
NUMBER_FORMAT = ".10g"
ROUND_NAME = "round"
EXPRESSION_MODE = "eval"


class TemplateError(ValueError):
    pass


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class IntParam(_Strict):
    kind: Literal["int"]
    min: StrictInt
    max: StrictInt

    @model_validator(mode="after")
    def ordered(self) -> "IntParam":
        if self.min > self.max:
            raise ValueError("min is above max")
        return self


class FloatParam(_Strict):
    kind: Literal["float"]
    min: StrictInt | StrictFloat
    max: StrictInt | StrictFloat
    step: StrictInt | StrictFloat = Field(gt=0)

    @model_validator(mode="after")
    def ordered(self) -> "FloatParam":
        if self.min > self.max:
            raise ValueError("min is above max")
        return self


class ChoiceParam(_Strict):
    kind: Literal["choice"]
    values: list[StrictStr | StrictInt | StrictFloat] = Field(min_length=1)


Param = Annotated[IntParam | FloatParam | ChoiceParam, Field(discriminator="kind")]


class Template(_Strict):
    params: dict[str, Param] = Field(min_length=1)

    @model_validator(mode="after")
    def names_are_identifiers(self) -> "Template":
        for name in self.params:
            if PARAM_NAME.fullmatch(name) is None:
                raise ValueError(f"{name!r} is not a parameter name")
        return self


def _power(base: float, exponent: float) -> float:
    if abs(exponent) > MAX_EXPONENT:
        raise TemplateError(f"an exponent above {MAX_EXPONENT} is not allowed")
    return operator.pow(base, exponent)


BINARY_OPERATORS: dict[type[ast.operator], Callable[[Any, Any], Any]] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: _power,
}
UNARY_OPERATORS: dict[type[ast.unaryop], Callable[[Any], Any]] = {ast.UAdd: operator.pos, ast.USub: operator.neg}


def _is_number(value: object) -> bool:
    return isinstance(value, int | float) and not isinstance(value, bool)


def _draw(param: IntParam | FloatParam | ChoiceParam, generator: random.Random) -> int | float | str:
    if isinstance(param, IntParam):
        return generator.randint(param.min, param.max)
    if isinstance(param, ChoiceParam):
        return generator.choice(param.values)
    steps = math.floor((param.max - param.min) / param.step + STEP_SLACK)
    return round(param.min + generator.randint(0, steps) * param.step, VALUE_DECIMALS)


def make_params(template: dict[str, Any], seed: str) -> dict[str, Any]:
    try:
        parsed = Template.model_validate(template)
    except ValidationError as error:
        raise TemplateError(str(error)) from error
    generator = random.Random(seed)
    return {name: _draw(parsed.params[name], generator) for name in sorted(parsed.params)}


def new_variant(
    item_id: str, review_no: int, template: dict[str, Any], previous: dict[str, Any] | None
) -> dict[str, Any]:
    base = f"{item_id}:{review_no}"
    seeds = [base, *(f"{base}:{retry}" for retry in range(1, RETRY_SEEDS + 1))]
    drawn = [make_params(template, seed) for seed in seeds]
    return next((params for params in drawn if params != previous), drawn[0])


def _param_number(name: str, params: dict[str, Any]) -> int | float:
    value = params.get(name)
    if not _is_number(value):
        raise TemplateError(f"{name!r} is not a numeric parameter")
    return value


def _evaluate(node: ast.AST, params: dict[str, Any]) -> int | float:
    match node:
        case ast.Expression(body=body):
            return _evaluate(body, params)
        case ast.Constant(value=value) if _is_number(value):
            return value
        case ast.Name(id=name):
            return _param_number(name, params)
        case ast.UnaryOp(op=op, operand=operand) if type(op) in UNARY_OPERATORS:
            return UNARY_OPERATORS[type(op)](_evaluate(operand, params))
        case ast.BinOp(op=op, left=left, right=right) if type(op) in BINARY_OPERATORS:
            return BINARY_OPERATORS[type(op)](_evaluate(left, params), _evaluate(right, params))
        case ast.Call(func=ast.Name(id=name), args=args, keywords=[]) if name == ROUND_NAME and 1 <= len(args) <= 2:
            return round(*(_evaluate(argument, params) for argument in args))
    raise TemplateError(f"{type(node).__name__} is not allowed in an expression")


def _expression_value(source: str, params: dict[str, Any]) -> int | float:
    try:
        value = _evaluate(ast.parse(source, mode=EXPRESSION_MODE), params)
    except SyntaxError as error:
        raise TemplateError(f"{source!r} is not an expression") from error
    except (ArithmeticError, TypeError, ValueError) as error:
        raise TemplateError(f"{source!r} cannot be evaluated: {error}") from error
    if not _is_number(value) or not math.isfinite(value):
        raise TemplateError(f"{source!r} is not a finite number")
    return value


def _text(value: object) -> str:
    return format(value, NUMBER_FORMAT) if _is_number(value) else str(value)


def _placeholder_value(match: re.Match[str], params: dict[str, Any]) -> int | float | str:
    is_expression, source = match.groups()
    if is_expression:
        return _expression_value(source, params)
    if source not in params:
        raise TemplateError(f"the template has no parameter {source!r}")
    return params[source]


def _render_text(text: str, params: dict[str, Any]) -> Any:
    whole = PLACEHOLDER.fullmatch(text)
    if whole is not None and whole.group(1):
        return _placeholder_value(whole, params)
    return PLACEHOLDER.sub(lambda match: _text(_placeholder_value(match, params)), text)


def render_variant(obj: Any, params: dict[str, Any]) -> Any:
    if isinstance(obj, str):
        return _render_text(obj, params)
    if isinstance(obj, dict):
        return {key: render_variant(value, params) for key, value in obj.items()}
    if isinstance(obj, list):
        return [render_variant(value, params) for value in obj]
    return obj
