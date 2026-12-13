from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, JsonValue, ValidationError, model_validator

from organon.api.error_shape import field_path
from organon.errors import ErrorCode, Invalid

RUBRIC_RECIPE = "rubric"
RUBRIC_FIELD = "rubric"
MAX_CRITERIA = 10
MIN_LEVELS = 2
MAX_LEVELS = 6
MAX_COMMENT_CHARS = 4000


class RubricLevel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    score: Annotated[float, Field(ge=0.0, le=1.0)]
    description: Annotated[str, Field(min_length=1)]


class RubricCriterion(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: Annotated[str, Field(min_length=1)]
    title: Annotated[str, Field(min_length=1)]
    weight: Annotated[float, Field(gt=0.0)]
    levels: Annotated[list[RubricLevel], Field(min_length=MIN_LEVELS, max_length=MAX_LEVELS)]

    @model_validator(mode="after")
    def _levels_ascend_and_differ(self) -> "RubricCriterion":
        scores = [level.score for level in self.levels]
        if scores != sorted(set(scores)):
            raise ValueError("level scores must ascend with no repeat")
        if len({level.description for level in self.levels}) != len(self.levels):
            raise ValueError("level descriptions must differ")
        return self


class Rubric(BaseModel):
    model_config = ConfigDict(extra="forbid")

    criteria: Annotated[list[RubricCriterion], Field(min_length=1, max_length=MAX_CRITERIA)]

    @model_validator(mode="after")
    def _ids_differ(self) -> "Rubric":
        if len({criterion.id for criterion in self.criteria}) != len(self.criteria):
            raise ValueError("criterion ids must differ")
        return self


def rubric_problems(rubric: dict[str, JsonValue] | None, required: bool) -> list[tuple[str, str]]:
    if rubric is None:
        return [(RUBRIC_FIELD, "this item type needs a rubric")] if required else []
    try:
        Rubric.model_validate(rubric)
    except ValidationError as error:
        return [(field_path((RUBRIC_FIELD, *problem["loc"])), problem["msg"]) for problem in error.errors(include_url=False)]
    return []


def parse_rubric(rubric: dict[str, JsonValue]) -> Rubric:
    return Rubric.model_validate(rubric)


def recipe_answer(rubric: Rubric) -> dict[str, JsonValue]:
    return {
        "criteria": [
            {
                "id": criterion.id,
                "weight": criterion.weight,
                "levels": [{"level": level.description, "points": level.score} for level in criterion.levels],
            }
            for criterion in rubric.criteria
        ]
    }


def recipe_given(rubric: Rubric, levels: dict[str, JsonValue], root: str) -> dict[str, JsonValue]:
    chosen = {criterion.id: _level_description(criterion, levels.get(criterion.id), f"{root}.{criterion.id}") for criterion in rubric.criteria}
    unknown = next((name for name in levels if name not in chosen), None)
    if unknown is not None:
        raise Invalid(ErrorCode.SCHEMA_VIOLATION, f"the rubric has no criterion {unknown}", f"{root}.{unknown}")
    return {"levels": chosen}


def _level_description(criterion: RubricCriterion, index: JsonValue, field: str) -> str:
    if isinstance(index, bool) or not isinstance(index, int) or not 0 <= index < len(criterion.levels):
        message = f"give a level index from 0 to {len(criterion.levels) - 1} for criterion {criterion.id}"
        raise Invalid(ErrorCode.SCHEMA_VIOLATION, message, field)
    return criterion.levels[index].description


def level_index(criterion: RubricCriterion, description: str) -> int:
    return next(index for index, level in enumerate(criterion.levels) if level.description == description)

