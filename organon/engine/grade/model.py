from enum import StrEnum
from typing import Annotated, TypeVar

from pydantic import BaseModel, ConfigDict, Field, JsonValue, Strict, StrictBool, StrictInt, StrictStr, ValidationError

JsonObject = dict[str, JsonValue]
Number = Annotated[float, Strict()]
Fraction = Annotated[float, Field(ge=0.0, le=1.0)]


class Recipe(StrEnum):
    exact = "exact"
    choice = "choice"
    set = "set"
    text = "text"
    order = "order"
    regions = "regions"
    tests = "tests"
    checks = "checks"
    steps = "steps"
    rubric = "rubric"
    self = "self"
    NUMERIC = "numeric"
    SYMBOLIC = "symbolic"
    DRILL = "drill"
    STEPS_ITEM = "steps-item"
    PARSONS = "parsons"
    IMAGE_REGIONS = "image-regions"
    METRICS = "metrics"


class StepScore(BaseModel):
    model_config = ConfigDict(frozen=True)

    step: int
    score: Fraction
    step_id: str | None = None
    feedback: str | None = None


class CriterionLevel(BaseModel):
    model_config = ConfigDict(frozen=True)

    criterion: str
    level: str
    points: float
    max_points: float


class GradeResult(BaseModel):
    model_config = ConfigDict(frozen=True)

    score: Fraction
    feedback: str
    steps: list[StepScore] | None = None
    criteria: list[CriterionLevel] | None = None


class GradeInputError(Exception):
    def __init__(self, field: str, message: str) -> None:
        super().__init__(f"{field}: {message}")
        self.field = field
        self.message = message


class Shape(BaseModel):
    model_config = ConfigDict(frozen=True)


Shaped = TypeVar("Shaped", bound=BaseModel)


def parse_shape(model: type[Shaped], data: JsonObject, prefix: str = "") -> Shaped:
    try:
        return model.model_validate(data)
    except ValidationError as error:
        first = error.errors()[0]
        location = ".".join(str(part) for part in first["loc"])
        raise GradeInputError(prefix + location, first["msg"]) from error


class Tolerance(Shape):
    abs: Annotated[Number, Field(ge=0.0)] = 0.0
    rel: Annotated[Number, Field(ge=0.0)] = 0.0


class NumericBody(Shape):
    unit: StrictStr


class NumericAnswer(Shape):
    value: Number
    unit: StrictStr
    tolerance: Tolerance = Tolerance()


class NumericGiven(Shape):
    value: StrictStr


class SymbolicForm(StrEnum):
    ANY = "any"
    EXPANDED = "expanded"
    FACTORED = "factored"


class SymbolicBody(Shape):
    variables: Annotated[
        list[Annotated[StrictStr, Field(pattern=r"^[a-zA-Z][a-zA-Z0-9_]{0,15}$")]],
        Field(min_length=1, max_length=10),
    ]


class SymbolicAnswer(Shape):
    expression: StrictStr
    form: SymbolicForm = SymbolicForm.ANY


class SymbolicGiven(Shape):
    expression: StrictStr


class MetricDirection(StrEnum):
    HIGHER = "higher"
    LOWER = "lower"


class MetricSpec(Shape):
    name: StrictStr
    label: StrictStr
    unit: StrictStr
    target: Number
    direction: MetricDirection


class MetricsBody(Shape):
    metrics: list[MetricSpec]


class MetricsGiven(Shape):
    values: dict[StrictStr, Number]


class ExactAnswer(Shape):
    value: JsonValue


class ChoiceAnswer(Shape):
    correct: list[StrictInt]


class ChoiceGiven(Shape):
    selected: list[StrictInt]


class ValueList(Shape):
    values: list[StrictStr]


class TextAnswer(Shape):
    accepted: list[StrictStr]


class TextGiven(Shape):
    text: StrictStr


class TextParams(Shape):
    ignore_accents: StrictBool = True
    similarity: Annotated[Number, Field(ge=0.0, le=1.0)] | None = None


class OrderLine(Shape):
    id: StrictStr
    indent: StrictInt


class OrderShape(Shape):
    lines: list[OrderLine]


class Region(Shape):
    label: StrictStr
    box: Annotated[list[Number], Field(min_length=4, max_length=4)]


class RegionsAnswer(Shape):
    regions: list[Region]


class Mark(Shape):
    label: StrictStr
    point: Annotated[list[Number], Field(min_length=2, max_length=2)]


class RegionsGiven(Shape):
    marks: list[Mark]


class TestSpec(Shape):
    name: StrictStr
    hidden: StrictBool = False


class TestsAnswer(Shape):
    tests: list[TestSpec]


class TestOutcome(Shape):
    name: StrictStr
    passed: StrictBool
    message: StrictStr = ""


class CodeRunResult(Shape):
    tests: list[TestOutcome]
    timed_out: StrictBool = False
    memory_exceeded: StrictBool = False


class TestsGiven(Shape):
    result: CodeRunResult


class CheckSpec(Shape):
    check: StrictStr


class ChecksAnswer(Shape):
    checks: list[CheckSpec]


class CheckOutcome(Shape):
    check: StrictStr
    passed: StrictBool
    message: StrictStr = ""


class ChecksGiven(Shape):
    results: list[CheckOutcome]


class StepSpec(Shape):
    weight: Annotated[Number, Field(gt=0.0)]
    recipe: Recipe
    params: JsonObject = Field(default_factory=dict)
    answer: JsonObject = Field(default_factory=dict)


class StepsAnswer(Shape):
    steps: Annotated[list[StepSpec], Field(min_length=1)]


class StepsGiven(Shape):
    steps: list[JsonObject]


class RubricLevel(Shape):
    level: StrictStr
    points: Annotated[Number, Field(ge=0.0)]


class RubricCriterion(Shape):
    id: StrictStr
    weight: Annotated[Number, Field(gt=0.0)]
    levels: Annotated[list[RubricLevel], Field(min_length=1)]


class RubricAnswer(Shape):
    criteria: Annotated[list[RubricCriterion], Field(min_length=1)]


class RubricGiven(Shape):
    levels: dict[StrictStr, StrictStr]


class SelfGiven(Shape):
    rating: Annotated[StrictInt, Field(ge=1, le=4)]


def json_equal(left: JsonValue, right: JsonValue) -> bool:
    if isinstance(left, bool) or isinstance(right, bool):
        return isinstance(left, bool) and isinstance(right, bool) and left == right
    if isinstance(left, dict) and isinstance(right, dict):
        return left.keys() == right.keys() and all(json_equal(left[key], right[key]) for key in left)
    if isinstance(left, list) and isinstance(right, list):
        return len(left) == len(right) and all(json_equal(a, b) for a, b in zip(left, right, strict=True))
    return type(left) in (type(right), int, float) and type(right) in (type(left), int, float) and left == right


class DrillBody(Shape):
    time_limit_ms: Annotated[StrictInt, Field(ge=1)]


class DrillAnswer(Shape):
    labels: dict[StrictStr, StrictStr]


class DrillResponse(Shape):
    stimulus_id: StrictStr
    category: StrictStr | None
    response_ms: Annotated[StrictInt, Field(ge=0)]


class DrillGiven(Shape):
    responses: list[DrillResponse]


class StepItemSpec(Shape):
    step_id: StrictStr
    recipe: Recipe
    params: JsonObject = Field(default_factory=dict)
    answer: JsonObject = Field(default_factory=dict)
    weight: Annotated[Number, Field(gt=0.0)] = 1.0


class StepItemAnswer(Shape):
    steps: Annotated[list[StepItemSpec], Field(min_length=1)]


class StepItemEntry(Shape):
    step_id: StrictStr
    given: JsonObject


class StepItemGiven(Shape):
    steps: list[StepItemEntry]


class StepBodyEntry(Shape):
    step_id: StrictStr
    unit: StrictStr | None = None


class StepItemBody(Shape):
    steps: list[StepBodyEntry]


class ParsonsLine(Shape):
    line_id: StrictStr
    indent: Annotated[StrictInt, Field(ge=0, le=8)]


class ParsonsBody(Shape):
    indent: StrictBool = True


class ParsonsAnswer(Shape):
    order: list[ParsonsLine]
    distractors: list[StrictStr] = Field(default_factory=list)


class ParsonsGiven(Shape):
    order: list[ParsonsLine]


class ImageMark(Shape):
    label: StrictStr
    x: Annotated[Number, Field(ge=0.0, le=1.0)]
    y: Annotated[Number, Field(ge=0.0, le=1.0)]


class ImageMarksGiven(Shape):
    marks: list[ImageMark]
