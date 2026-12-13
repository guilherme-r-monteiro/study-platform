from pathlib import Path

from pydantic import JsonValue

from organon.engine.grade.model import GradeInputError, GradeResult, JsonObject, Recipe
from organon.engine.grade.recipes import grade
from organon.engine.grade.tool_checks import grade_check_results, recipe_results
from organon.engine.grade_service import rubric_result
from organon.errors import OrganonError
from organon.kit.checks.worker import open_worker
from organon.kit.files import FixtureUnreadable, fixture_files, inside_folder, read_object
from organon.kit.manifest import Manifest
from organon.kit.report import CheckResult, check_result
from organon.plugins.worker_process import WorkerProcess

CHECK_ID = "grade.fixtures_match"
CHECK_IDS = (CHECK_ID,)
FIXTURE_PATTERN = "*.json"
GRADE_FIXTURE_DIR = "grade"
SCORE_TOLERANCE = 0.001
WORKER_TIMEOUT_S = 10.0
PER_FIXTURE_RECIPES = frozenset({Recipe.NUMERIC, Recipe.SYMBOLIC})
TOOL_VIEW = "tool"


def object_field(data: dict[str, JsonValue], name: str) -> JsonObject:
    value = data.get(name)
    return value if isinstance(value, dict) else {}


def fixture_folder(manifest: Manifest, name: str) -> Path | None:
    return inside_folder(manifest.folder, f"{manifest.text('fixtures') or 'fixtures'}/{name}")


def run(manifest: Manifest) -> list[CheckResult]:
    spec = object_field(manifest.kind_fields, "grade")
    folder = fixture_folder(manifest, GRADE_FIXTURE_DIR)
    files = fixture_files(folder, FIXTURE_PATTERN) if folder else []
    if not files:
        return [check_result(CHECK_ID, [f"no fixture in {manifest.text('fixtures') or 'fixtures'}/{GRADE_FIXTURE_DIR}"])]
    if spec.get("worker") is True and manifest.worker:
        return [check_result(CHECK_ID, _worker_problems(manifest, files))]
    if spec.get("recipe") in PER_FIXTURE_RECIPES:
        return [check_result(f"{CHECK_ID}:{path.stem}", _recipe_problems(spec, path)) for path in files]
    if manifest.kind_fields.get("view") == TOOL_VIEW:
        return [check_result(CHECK_ID, [problem for path in files for problem in _tool_state_problems(path)])]
    return [check_result(CHECK_ID, [problem for path in files for problem in _recipe_problems(spec, path)])]


def _recipe_problems(spec: JsonObject, path: Path) -> list[str]:
    try:
        fixture = read_object(path)
        result = _fixture_result(spec, fixture)
    except FixtureUnreadable as error:
        return [str(error)]
    except (GradeInputError, ValueError, OrganonError) as error:
        return [f"{path.name}: {error}"]
    return _comparison_problems(path.name, fixture, result.score, result.feedback)


def _fixture_result(spec: JsonObject, fixture: JsonObject) -> GradeResult:
    recipe = Recipe(str(spec.get("recipe")))
    given = object_field(fixture, "input")
    if recipe == Recipe.rubric:
        rubric = fixture.get("rubric")
        return rubric_result(rubric if isinstance(rubric, dict) else None, given.get("levels"), "input.levels")
    return grade(recipe, object_field(spec, "params"), object_field(fixture, "body"), object_field(fixture, "answer"), given)


def _tool_state_problems(path: Path) -> list[str]:
    try:
        fixture = read_object(path)
        checks = object_field(fixture, "answer").get("checks")
        specs = [spec for spec in checks if isinstance(spec, dict)] if isinstance(checks, list) else []
        result = grade_check_results(recipe_results(object_field(object_field(fixture, "input"), "state"), specs, {}))
    except FixtureUnreadable as error:
        return [str(error)]
    return _comparison_problems(path.name, fixture, result.score, result.feedback)


def _worker_problems(manifest: Manifest, files: list[Path]) -> list[str]:
    worker = open_worker(manifest)
    try:
        return [problem for path in files for problem in _worker_fixture_problems(worker, path)]
    finally:
        worker.close()


def _worker_fixture_problems(worker: WorkerProcess, path: Path) -> list[str]:
    try:
        fixture = read_object(path)
        params: dict[str, JsonValue] = {"body": object_field(fixture, "body"), "answer": object_field(fixture, "answer"), "input": object_field(fixture, "input"), "context": {}}
        reply = worker.call("grade", params, WORKER_TIMEOUT_S)
    except FixtureUnreadable as error:
        return [str(error)]
    except OrganonError as error:
        return [f"{path.name}: {error.message}"]
    score, feedback = reply.get("score"), reply.get("feedback", "")
    if not isinstance(score, int | float) or isinstance(score, bool):
        return [f"{path.name}: worker reply has no numeric score"]
    return _comparison_problems(path.name, fixture, float(score), feedback if isinstance(feedback, str) else "")


def _comparison_problems(name: str, fixture: dict[str, JsonValue], score: float, feedback: str) -> list[str]:
    expected = fixture.get("expected_score")
    if isinstance(expected, bool) or not isinstance(expected, int | float):
        return [f"{name}: expected_score is not a number"]
    problems = [] if abs(score - expected) <= SCORE_TOLERANCE else [f"{name}: score {score:.4f} is not the expected {expected}"]
    wanted = fixture.get("expected_feedback")
    if isinstance(wanted, str) and wanted not in feedback:
        problems.append(f"{name}: feedback does not contain {wanted!r}")
    return problems
