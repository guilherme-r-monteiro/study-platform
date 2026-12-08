from dataclasses import dataclass
from enum import StrEnum

from jsonschema import Draft202012Validator
from pydantic import JsonValue, ValidationError

from organon.api.error_shape import field_path
from organon.engine.grade import recipes
from organon.engine.grade.model import GradeInputError, GradeResult, Recipe
from organon.engine.rating_policy import MAX_SELF_RATING, MIN_SELF_RATING, GradedRating, rating_from_grade
from organon.errors import ErrorCode, Invalid
from organon.plugins.catalog import ItemTypeInfo
from organon.plugins.host import PluginHost

CONTENT_ROOT = "content"
SELF_RATING_FIELD = "rating"
WORKER_GRADE_METHOD = "grade"
WORKER_TIMEOUT_S = 10.0
EMPTY_PARAMS: dict[str, JsonValue] = {}


class Grader(StrEnum):
    RULE = "rule"
    PLUGIN = "plugin"
    SELF = "self"
    AGENT = "agent"


@dataclass(frozen=True)
class GradableItem:
    body: dict[str, JsonValue]
    answer: dict[str, JsonValue]


@dataclass(frozen=True)
class GradedInput:
    grader: Grader
    result: GradeResult
    rating: GradedRating


def check_content(type_info: ItemTypeInfo, content: dict[str, JsonValue]) -> None:
    error = next(iter(Draft202012Validator(type_info.schemas.input).iter_errors(content)), None)
    if error is not None:
        raise Invalid(ErrorCode.SCHEMA_VIOLATION, error.message, field_path((CONTENT_ROOT, *error.absolute_path)))


def grade_input(
    host: PluginHost, item: GradableItem, type_info: ItemTypeInfo, content: dict[str, JsonValue]
) -> GradedInput:
    check_content(type_info, content)
    thresholds = type_info.thresholds
    if type_info.self_rated:
        rating = _self_rating(content)
        result = recipes.grade(Recipe.self, EMPTY_PARAMS, item.body, item.answer, content)
        return GradedInput(Grader.SELF, result, rating_from_grade(None, rating, **thresholds.model_dump()))
    if "recipe" in type_info.grade:
        grader, result = Grader.RULE, _rule_grade(type_info, item, content)
    else:
        grader, result = Grader.PLUGIN, _worker_grade(host, type_info, item, content)
    return GradedInput(grader, result, rating_from_grade(result.score, None, **thresholds.model_dump()))


def _self_rating(content: dict[str, JsonValue]) -> int:
    rating = content.get(SELF_RATING_FIELD)
    if not isinstance(rating, int) or isinstance(rating, bool) or not MIN_SELF_RATING <= rating <= MAX_SELF_RATING:
        raise Invalid(ErrorCode.SCHEMA_VIOLATION, "a self-rated item needs a rating from 1 to 4", "content.rating")
    return rating


def _rule_grade(type_info: ItemTypeInfo, item: GradableItem, content: dict[str, JsonValue]) -> GradeResult:
    params = type_info.grade.get("params") or EMPTY_PARAMS
    try:
        return recipes.grade(Recipe(str(type_info.grade["recipe"])), params, item.body, item.answer, content)
    except GradeInputError as error:
        raise Invalid(ErrorCode.SCHEMA_VIOLATION, error.message, f"{CONTENT_ROOT}.{error.field}") from error


def _worker_grade(
    host: PluginHost, type_info: ItemTypeInfo, item: GradableItem, content: dict[str, JsonValue]
) -> GradeResult:
    params: dict[str, JsonValue] = {"body": item.body, "answer": item.answer, "input": content}
    reply = host.call_worker(type_info.plugin_id, type_info.version, WORKER_GRADE_METHOD, params, WORKER_TIMEOUT_S)
    try:
        return GradeResult.model_validate(reply)
    except ValidationError as error:
        raise Invalid(ErrorCode.WORKER_BAD_REPLY, f"the grade of {type_info.type} is not valid: {error}") from error
