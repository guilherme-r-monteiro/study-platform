import json
import unicodedata
from collections.abc import Callable
from difflib import SequenceMatcher

from pydantic import JsonValue

from organon.engine.grade.model import (
    CheckOutcome,
    ChecksAnswer,
    ChecksGiven,
    ChoiceAnswer,
    ChoiceGiven,
    CriterionLevel,
    ExactAnswer,
    GradeInputError,
    GradeResult,
    JsonObject,
    OrderLine,
    OrderShape,
    Recipe,
    RegionsAnswer,
    RegionsGiven,
    RubricAnswer,
    RubricCriterion,
    RubricGiven,
    SelfGiven,
    StepScore,
    StepSpec,
    StepsAnswer,
    StepsGiven,
    TestOutcome,
    TestSpec,
    TestsAnswer,
    TestsGiven,
    TextAnswer,
    TextGiven,
    TextParams,
    ValueList,
    json_equal,
    parse_shape as _shape,
)
from organon.engine.grade import structured
from organon.engine.grade.drill import grade_drill
from organon.engine.grade.metrics import grade_metrics
from organon.engine.grade.numeric import grade_numeric
from organon.engine.grade.symbolic import grade_symbolic

CORRECT = "Correct."
SELF_RATING_STEPS = 3
ANSWER_PREFIX = "answer."
PARAMS_PREFIX = "params."

Grader = Callable[[JsonObject, JsonObject, JsonObject, JsonObject], GradeResult]


def grade(recipe: Recipe, params: JsonObject, body: JsonObject, answer: JsonObject, given: JsonObject) -> GradeResult:
    return _GRADERS[Recipe(recipe)](params, body, answer, given)


def normalize(text: str, ignore_accents: bool = True) -> str:
    folded = " ".join(unicodedata.normalize("NFC", text).casefold().split())
    if not ignore_accents:
        return folded
    stripped = "".join(char for char in unicodedata.normalize("NFD", folded) if not unicodedata.combining(char))
    return unicodedata.normalize("NFC", stripped)


def _result(
    score: float,
    feedback: str,
    steps: list[StepScore] | None = None,
    criteria: list[CriterionLevel] | None = None,
) -> GradeResult:
    return GradeResult(score=min(1.0, max(0.0, score)), feedback=feedback, steps=steps, criteria=criteria)


def _ratio(part: int, whole: int) -> float:
    return part / whole if whole else 1.0


def _show(value: JsonValue) -> str:
    return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)


def _exact(params: JsonObject, body: JsonObject, answer: JsonObject, given: JsonObject) -> GradeResult:
    expected = _shape(ExactAnswer, answer, ANSWER_PREFIX).value
    if json_equal(expected, _shape(ExactAnswer, given).value):
        return _result(1.0, CORRECT)
    return _result(0.0, f"The correct answer is: {_show(expected)}")


def _choice(params: JsonObject, body: JsonObject, answer: JsonObject, given: JsonObject) -> GradeResult:
    correct = set(_shape(ChoiceAnswer, answer, ANSWER_PREFIX).correct)
    selected = set(_shape(ChoiceGiven, given).selected)
    hits = len(correct & selected)
    wrong = len(selected - correct)
    score = _ratio(hits - wrong, len(correct)) if len(correct) > 1 else float(selected == correct)
    if selected == correct:
        return _result(1.0, CORRECT)
    return _result(score, "Correct options: " + ", ".join(str(index + 1) for index in sorted(correct)))


def _set(params: JsonObject, body: JsonObject, answer: JsonObject, given: JsonObject) -> GradeResult:
    accents = _shape(TextParams, params, PARAMS_PREFIX).ignore_accents
    expected = {normalize(value, accents): value for value in _shape(ValueList, answer, ANSWER_PREFIX).values}
    offered = {normalize(value, accents): value for value in _shape(ValueList, given).values}
    missing = [value for key, value in expected.items() if key not in offered]
    extra = [value for key, value in offered.items() if key not in expected]
    score = _ratio(len(expected.keys() & offered.keys()), len(expected.keys() | offered.keys()))
    parts = [f"Missing: {', '.join(missing)}." if missing else "", f"Not expected: {', '.join(extra)}." if extra else ""]
    return _result(score, " ".join(part for part in parts if part) or CORRECT)


def _text(params: JsonObject, body: JsonObject, answer: JsonObject, given: JsonObject) -> GradeResult:
    options = _shape(TextParams, params, PARAMS_PREFIX)
    accepted = _shape(TextAnswer, answer, ANSWER_PREFIX).accepted
    typed = normalize(_shape(TextGiven, given).text, options.ignore_accents)
    if any(_text_matches(typed, normalize(item, options.ignore_accents), options.similarity) for item in accepted):
        return _result(1.0, CORRECT)
    return _result(0.0, f"Accepted answer: {accepted[0] if accepted else ''}")


def _text_matches(typed: str, accepted: str, similarity: float | None) -> bool:
    if typed == accepted:
        return True
    return similarity is not None and SequenceMatcher(None, accepted, typed).ratio() >= similarity


def _order(params: JsonObject, body: JsonObject, answer: JsonObject, given: JsonObject) -> GradeResult:
    expected = _shape(OrderShape, answer, ANSWER_PREFIX).lines
    offered = _shape(OrderShape, given).lines
    whole = max(len(expected), len(offered))
    common = _longest_common_subsequence(expected, offered)
    return _result(_ratio(common, whole), f"{common} of {whole} lines in place.")


def _longest_common_subsequence(left: list[OrderLine], right: list[OrderLine]) -> int:
    previous = [0] * (len(right) + 1)
    for line in left:
        current = [0]
        for column, other in enumerate(right):
            current.append(previous[column] + 1 if line == other else max(previous[column + 1], current[column]))
        previous = current
    return previous[-1]


def _regions(params: JsonObject, body: JsonObject, answer: JsonObject, given: JsonObject) -> GradeResult:
    accents = _shape(TextParams, params, PARAMS_PREFIX).ignore_accents
    regions = _shape(RegionsAnswer, answer, ANSWER_PREFIX).regions
    marks = _shape(RegionsGiven, given).marks
    candidates = [
        [index for index, mark in enumerate(marks) if _mark_in_region(mark.label, mark.point, region.label, region.box, accents)]
        for region in regions
    ]
    matched = _maximum_matching(candidates)
    whole = max(len(regions), len(marks))
    return _result(_ratio(matched, whole), f"{matched} of {whole} regions correct.")


def _mark_in_region(mark_label: str, point: list[float], region_label: str, box: list[float], accents: bool) -> bool:
    x0, y0, x1, y1 = box
    inside = x0 <= point[0] <= x1 and y0 <= point[1] <= y1
    return inside and normalize(mark_label, accents) == normalize(region_label, accents)


def _maximum_matching(candidates: list[list[int]]) -> int:
    owner: dict[int, int] = {}

    def assign(region: int, seen: set[int]) -> bool:
        for mark in candidates[region]:
            if mark in seen:
                continue
            seen.add(mark)
            if mark not in owner or assign(owner[mark], seen):
                owner[mark] = region
                return True
        return False

    return sum(assign(region, set()) for region in range(len(candidates)))


def _tests(params: JsonObject, body: JsonObject, answer: JsonObject, given: JsonObject) -> GradeResult:
    expected = _shape(TestsAnswer, answer, ANSWER_PREFIX).tests
    run = _shape(TestsGiven, given).result
    outcomes = {outcome.name: outcome for outcome in run.tests}
    stopped = run.timed_out or run.memory_exceeded
    failed = [spec for spec in expected if stopped or spec.name not in outcomes or not outcomes[spec.name].passed]
    passed = len(expected) - len(failed)
    lines = [f"{passed} of {len(expected)} tests passed."]
    lines += [_test_line(spec, outcomes.get(spec.name)) for spec in expected if not spec.hidden and not stopped]
    hidden_failed = sum(1 for spec in failed if spec.hidden)
    lines += [f"Hidden tests failed: {hidden_failed}."] if hidden_failed and not stopped else []
    lines += ["The run timed out."] if run.timed_out else ["The run used too much memory."] if run.memory_exceeded else []
    hidden_total = sum(1 for spec in expected if spec.hidden)
    lines += [f"Hidden tests: {hidden_total - hidden_failed} of {hidden_total} passed."] if hidden_total else []
    return _result(0.0 if stopped else _ratio(passed, len(expected)), "\n".join(lines))


def _test_line(spec: TestSpec, outcome: TestOutcome | None) -> str:
    if outcome is None:
        return f"- {spec.name}: not run"
    return f"- {spec.name}: {outcome.message}" if not outcome.passed else f"- {spec.name}: passed"


def _checks(params: JsonObject, body: JsonObject, answer: JsonObject, given: JsonObject) -> GradeResult:
    names = [spec.check for spec in _shape(ChecksAnswer, answer, ANSWER_PREFIX).checks]
    outcomes = {outcome.check: outcome for outcome in _shape(ChecksGiven, given).results}
    lines = [_check_line(name, outcomes.get(name)) for name in names]
    passed = sum(1 for name in names if name in outcomes and outcomes[name].passed)
    return _result(_ratio(passed, len(names)), "\n".join(lines))


def _check_line(name: str, outcome: CheckOutcome | None) -> str:
    if outcome is None:
        return f"✗ {name}: not reported"
    return f"{'✓' if outcome.passed else '✗'} {name}: {outcome.message}".rstrip(": ")


def _steps(params: JsonObject, body: JsonObject, answer: JsonObject, given: JsonObject) -> GradeResult:
    specs = _shape(StepsAnswer, answer, ANSWER_PREFIX).steps
    offered = _shape(StepsGiven, given).steps
    results = [_grade_step(number, spec, body, offered[number - 1] if number <= len(offered) else None) for number, spec in enumerate(specs, start=1)]
    total = sum(spec.weight for spec in specs)
    score = sum(spec.weight * result.score for spec, result in zip(specs, results, strict=True)) / total
    scores = [StepScore(step=number, score=result.score) for number, result in enumerate(results, start=1)]
    lines = [f"Step {number}: {result.feedback}" for number, result in enumerate(results, start=1)]
    return _result(score, "\n".join(lines), steps=scores)


def _grade_step(number: int, spec: StepSpec, body: JsonObject, given: JsonObject | None) -> GradeResult:
    if given is None:
        return _result(0.0, "Missing.")
    try:
        return grade(spec.recipe, spec.params, body, spec.answer, given)
    except GradeInputError as error:
        raise GradeInputError(f"steps[{number}].{error.field}", error.message) from error


def _rubric(params: JsonObject, body: JsonObject, answer: JsonObject, given: JsonObject) -> GradeResult:
    criteria = _shape(RubricAnswer, answer, ANSWER_PREFIX).criteria
    chosen = _shape(RubricGiven, given).levels
    levels = [_criterion_level(criterion, chosen.get(criterion.id)) for criterion in criteria]
    total = sum(criterion.weight for criterion in criteria)
    score = sum(criterion.weight * _ratio_of_points(level) for criterion, level in zip(criteria, levels, strict=True)) / total
    return _result(score, "\n".join(f"{level.criterion}: {level.level or 'not rated'}" for level in levels), criteria=levels)


def _criterion_level(criterion: RubricCriterion, chosen: str | None) -> CriterionLevel:
    points = {level.level: level.points for level in criterion.levels}
    if chosen is not None and chosen not in points:
        raise GradeInputError(f"levels.{criterion.id}", f"unknown level {chosen!r}")
    return CriterionLevel(criterion=criterion.id, level=chosen or "", points=points.get(chosen or "", 0.0), max_points=max(points.values()))


def _ratio_of_points(level: CriterionLevel) -> float:
    return level.points / level.max_points if level.max_points else 0.0


def _self(params: JsonObject, body: JsonObject, answer: JsonObject, given: JsonObject) -> GradeResult:
    rating = _shape(SelfGiven, given).rating
    return _result((rating - 1) / SELF_RATING_STEPS, "")


def _steps_item(params: JsonObject, body: JsonObject, answer: JsonObject, given: JsonObject) -> GradeResult:
    return structured.grade_steps_item(grade, body, answer, given)


def _parsons(params: JsonObject, body: JsonObject, answer: JsonObject, given: JsonObject) -> GradeResult:
    return structured.grade_parsons(grade, body, answer, given)


def _image_regions(params: JsonObject, body: JsonObject, answer: JsonObject, given: JsonObject) -> GradeResult:
    return structured.grade_image_regions(grade, normalize, answer, given)


_GRADERS: dict[Recipe, Grader] = {
    Recipe.exact: _exact,
    Recipe.choice: _choice,
    Recipe.set: _set,
    Recipe.text: _text,
    Recipe.order: _order,
    Recipe.regions: _regions,
    Recipe.tests: _tests,
    Recipe.checks: _checks,
    Recipe.steps: _steps,
    Recipe.rubric: _rubric,
    Recipe.self: _self,
    Recipe.NUMERIC: grade_numeric,
    Recipe.SYMBOLIC: grade_symbolic,
    Recipe.DRILL: grade_drill,
    Recipe.STEPS_ITEM: _steps_item,
    Recipe.PARSONS: _parsons,
    Recipe.IMAGE_REGIONS: _image_regions,
    Recipe.METRICS: grade_metrics,
}
