import re
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, JsonValue, StrictStr, ValidationError

from organon.engine.grade.model import JsonObject, Number, json_equal

PATH_TOKEN = re.compile(r"([^.\[\]]+)|\[(\d+)\]")


class Missing:
    pass


MISSING = Missing()


class StateCheck(StrEnum):
    state_field_range = "state_field_range"
    state_field_equals = "state_field_equals"
    state_count_where = "state_count_where"


class RangeParams(BaseModel):
    model_config = ConfigDict(frozen=True)

    path: StrictStr
    min: Number
    max: Number


class EqualsParams(BaseModel):
    model_config = ConfigDict(frozen=True)

    path: StrictStr
    value: JsonValue


class CountParams(BaseModel):
    model_config = ConfigDict(frozen=True)

    path: StrictStr
    field: StrictStr
    value: JsonValue
    min: Number
    max: Number


def value_at(state: JsonValue, path: str) -> JsonValue | Missing:
    current: JsonValue | Missing = state
    for key, index in PATH_TOKEN.findall(path):
        current = _step(current, key, index)
        if isinstance(current, Missing):
            return MISSING
    return current


def run_state_check(check: StateCheck, params: JsonObject, state: JsonObject) -> bool:
    try:
        return _RUNNERS[check](params, state)
    except ValidationError as error:
        raise ValueError(f"params of {check.value}: {error.errors()[0]['loc']}: {error.errors()[0]['msg']}") from error


def _step(current: JsonValue | Missing, key: str, index: str) -> JsonValue | Missing:
    if key and isinstance(current, dict):
        return current.get(key, MISSING)
    if index and isinstance(current, list) and int(index) < len(current):
        return current[int(index)]
    return MISSING


def _in_range(params: JsonObject, state: JsonObject) -> bool:
    bounds = RangeParams.model_validate(params)
    value = value_at(state, bounds.path)
    if isinstance(value, bool) or not isinstance(value, int | float):
        return False
    return bounds.min <= value <= bounds.max


def _equals(params: JsonObject, state: JsonObject) -> bool:
    expected = EqualsParams.model_validate(params)
    value = value_at(state, expected.path)
    return not isinstance(value, Missing) and json_equal(value, expected.value)


def _count_where(params: JsonObject, state: JsonObject) -> bool:
    spec = CountParams.model_validate(params)
    items = value_at(state, spec.path)
    if not isinstance(items, list):
        return False
    count = sum(1 for item in items if isinstance(item, dict) and spec.field in item and json_equal(item[spec.field], spec.value))
    return spec.min <= count <= spec.max


_RUNNERS = {
    StateCheck.state_field_range: _in_range,
    StateCheck.state_field_equals: _equals,
    StateCheck.state_count_where: _count_where,
}
