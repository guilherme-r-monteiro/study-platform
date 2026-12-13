from organon.engine.grade.model import (
    GradeInputError,
    GradeResult,
    JsonObject,
    MetricDirection,
    MetricSpec,
    MetricsBody,
    MetricsGiven,
    parse_shape,
)

MET_MARK = "✔"
MISSED_MARK = "✘"
VALUE_FORMAT = ".10g"


def grade_metrics(params: JsonObject, body: JsonObject, answer: JsonObject, given: JsonObject) -> GradeResult:
    specs = parse_shape(MetricsBody, body, "body.").metrics
    values = parse_shape(MetricsGiven, given).values
    missing = next((spec for spec in specs if spec.name not in values), None)
    if missing is not None:
        raise GradeInputError(f"values.{missing.name}", f"a value for {missing.name} is required")
    met = [_meets(spec, values[spec.name]) for spec in specs]
    lines = [_line(spec, values[spec.name], ok) for spec, ok in zip(specs, met, strict=True)]
    return GradeResult(score=sum(met) / len(specs), feedback="\n".join(lines))


def _meets(spec: MetricSpec, value: float) -> bool:
    return value >= spec.target if spec.direction == MetricDirection.HIGHER else value <= spec.target


def _line(spec: MetricSpec, value: float, met: bool) -> str:
    unit = f" {spec.unit}" if spec.unit else ""
    mark = MET_MARK if met else MISSED_MARK
    return f"{spec.label}: {value:{VALUE_FORMAT}}{unit} (target {spec.target:{VALUE_FORMAT}}{unit}) {mark}"
