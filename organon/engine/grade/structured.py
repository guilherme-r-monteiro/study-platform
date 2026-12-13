from collections import Counter
from collections.abc import Callable

from organon.engine.grade.model import (
    GradeInputError,
    GradeResult,
    ImageMark,
    ImageMarksGiven,
    JsonObject,
    ParsonsAnswer,
    ParsonsBody,
    ParsonsGiven,
    ParsonsLine,
    Recipe,
    Region,
    RegionsAnswer,
    StepBodyEntry,
    StepItemAnswer,
    StepItemBody,
    StepItemGiven,
    StepItemSpec,
    StepScore,
    parse_shape,
)

ANSWER_PREFIX = "answer."
BODY_PREFIX = "body."
CORRECT_LABEL = "correct"
WRONG_LABEL = "wrong"
MISSING = "Missing."
PERCENT = 100

GradeWith = Callable[[Recipe, JsonObject, JsonObject, JsonObject, JsonObject], GradeResult]
Fold = Callable[[str], str]


def grade_steps_item(grade: GradeWith, body: JsonObject, answer: JsonObject, given: JsonObject) -> GradeResult:
    specs = parse_shape(StepItemAnswer, answer, ANSWER_PREFIX).steps
    units = {entry.step_id: entry for entry in parse_shape(StepItemBody, body, BODY_PREFIX).steps}
    offered = {entry.step_id: entry.given for entry in parse_shape(StepItemGiven, given).steps}
    scores = [
        _grade_step(grade, number, spec, units.get(spec.step_id), offered.get(spec.step_id))
        for number, spec in enumerate(specs, start=1)
    ]
    total = sum(spec.weight for spec in specs)
    score = sum(spec.weight * step.score for spec, step in zip(specs, scores, strict=True)) / total
    feedback = "\n".join(f"{step.step_id}: {round(step.score * PERCENT)}%. {step.feedback}" for step in scores)
    return GradeResult(score=min(1.0, max(0.0, score)), feedback=feedback, steps=scores)


def _grade_step(
    grade: GradeWith, number: int, spec: StepItemSpec, entry: StepBodyEntry | None, given: JsonObject | None
) -> StepScore:
    if given is None:
        return StepScore(step=number, step_id=spec.step_id, score=0.0, feedback=MISSING)
    step_body: JsonObject = {"unit": entry.unit} if entry is not None and entry.unit is not None else {}
    try:
        result = grade(spec.recipe, spec.params, step_body, spec.answer, given)
    except GradeInputError as error:
        raise GradeInputError(f"steps[{number}].{error.field}", error.message) from error
    return StepScore(step=number, step_id=spec.step_id, score=result.score, feedback=result.feedback)


def grade_parsons(grade: GradeWith, body: JsonObject, answer: JsonObject, given: JsonObject) -> GradeResult:
    indented = parse_shape(ParsonsBody, body, BODY_PREFIX).indent
    expected = parse_shape(ParsonsAnswer, answer, ANSWER_PREFIX).order
    offered = parse_shape(ParsonsGiven, given).order
    return grade(Recipe.order, {}, {}, _order_shape(expected, indented), _order_shape(offered, indented))


def _order_shape(lines: list[ParsonsLine], indented: bool) -> JsonObject:
    return {"lines": [{"id": line.line_id, "indent": line.indent if indented else 0} for line in lines]}


def grade_image_regions(grade: GradeWith, fold: Fold, answer: JsonObject, given: JsonObject) -> GradeResult:
    regions = parse_shape(RegionsAnswer, answer, ANSWER_PREFIX).regions
    kept = _first_marks_per_label(parse_shape(ImageMarksGiven, given).marks, regions, fold)
    hits = {label: _label_hits(grade, fold, label, regions, kept) for label in dict.fromkeys(region.label for region in regions)}
    lines = [f"{label}: {CORRECT_LABEL if hit == _region_count(regions, fold, label) else WRONG_LABEL}" for label, hit in hits.items()]
    score = sum(hits.values()) / len(regions) if regions else 1.0
    return GradeResult(score=score, feedback="\n".join(lines))


def _region_count(regions: list[Region], fold: Fold, label: str) -> int:
    return sum(1 for region in regions if fold(region.label) == fold(label))


def _first_marks_per_label(marks: list[ImageMark], regions: list[Region], fold: Fold) -> list[ImageMark]:
    room = Counter(fold(region.label) for region in regions)
    kept: list[ImageMark] = []
    for mark in marks:
        key = fold(mark.label)
        if room[key] > 0:
            room[key] -= 1
            kept = [*kept, mark]
    return kept


def _label_hits(grade: GradeWith, fold: Fold, label: str, regions: list[Region], marks: list[ImageMark]) -> int:
    key = fold(label)
    own = [{"label": region.label, "box": region.box} for region in regions if fold(region.label) == key]
    given = [{"label": mark.label, "point": [mark.x, mark.y]} for mark in marks if fold(mark.label) == key]
    matched = grade(Recipe.regions, {}, {}, {"regions": own}, {"marks": given})
    return round(matched.score * max(len(own), len(given)))
