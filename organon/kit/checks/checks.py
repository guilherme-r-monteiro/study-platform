from dataclasses import dataclass
from pathlib import Path

from pydantic import JsonValue

from organon.engine.grade.model import JsonObject
from organon.engine.grade.state_checks import StateCheck, run_state_check
from organon.errors import OrganonError
from organon.kit.checks.grade import fixture_folder, object_field
from organon.kit.checks.worker import open_worker
from organon.kit.files import FixtureUnreadable, fixture_files, inside_folder, read_json, read_object
from organon.kit.manifest import Manifest
from organon.kit.report import CheckResult, check_result
from organon.plugins.worker_process import WorkerProcess

CHECK_ID = "checks.fixtures_match"
CHECK_IDS = (CHECK_ID,)
CHECKS_FIXTURE_DIR = "checks"
STATES_FIXTURE_DIR = "states"
WORKER_TIMEOUT_S = 10.0


@dataclass(frozen=True)
class CheckCase:
    check: str
    params: JsonObject
    expected: JsonValue


def run(manifest: Manifest) -> list[CheckResult]:
    folder = fixture_folder(manifest, CHECKS_FIXTURE_DIR)
    files = fixture_files(folder, "*.json") if folder else []
    if not files:
        return [check_result(CHECK_ID, [f"no fixture in {manifest.text('fixtures') or 'fixtures'}/{CHECKS_FIXTURE_DIR}"])]
    specs = object_field(manifest.kind_fields, "checks")
    worker = open_worker(manifest) if any(uses_worker(manifest, object_field(specs, name)) for name in specs) else None
    try:
        return [check_result(CHECK_ID, [problem for path in files for problem in _fixture_problems(manifest, specs, worker, path)])]
    finally:
        if worker:
            worker.close()


def uses_worker(manifest: Manifest, spec: JsonObject) -> bool:
    return manifest.worker is not None and (spec.get("worker") is True or "recipe" not in spec)


def fixture_state(manifest: Manifest, fixture: dict[str, JsonValue]) -> JsonObject:
    state = fixture.get("state")
    if not isinstance(state, str):
        return object_field(fixture, "state")
    target = inside_folder(manifest.folder, f"{manifest.text('fixtures') or 'fixtures'}/{STATES_FIXTURE_DIR}/{state}")
    if target is None:
        raise FixtureUnreadable(f"state {state} leaves the plugin folder")
    return read_object(target)


def fixture_cases(fixture: dict[str, JsonValue]) -> list[CheckCase]:
    checks, expected = fixture.get("checks"), fixture.get("expected")
    if not isinstance(checks, list):
        return [CheckCase(str(fixture.get("check")), object_field(fixture, "params"), expected)]
    if not isinstance(expected, list) or len(expected) != len(checks):
        raise ValueError("expected is not a list with one value per check")
    specs = [spec if isinstance(spec, dict) else {} for spec in checks]
    return [
        CheckCase(str(spec.get("check")), {name: value for name, value in spec.items() if name != "check"}, wanted)
        for spec, wanted in zip(specs, expected, strict=True)
    ]


def _fixture_problems(manifest: Manifest, specs: JsonObject, worker: WorkerProcess | None, path: Path) -> list[str]:
    try:
        fixture = read_json(path)
        if not isinstance(fixture, dict):
            raise FixtureUnreadable(f"{path.name} is not a JSON object")
        state = fixture_state(manifest, fixture)
        return [problem for case in fixture_cases(fixture) for problem in _case_problems(manifest, specs, worker, state, case, path)]
    except FixtureUnreadable as error:
        return [str(error)]
    except ValueError as error:
        return [f"{path.name}: {error}"]


def _case_problems(
    manifest: Manifest, specs: JsonObject, worker: WorkerProcess | None, state: JsonObject, case: CheckCase, path: Path
) -> list[str]:
    spec = object_field(specs, case.check)
    if not spec:
        return [f"{path.name}: check {case.check!r} is not in kind_fields.checks"]
    try:
        passed = _passed(manifest, spec, worker, state, case)
    except OrganonError as error:
        return [f"{path.name}: {error.message}"]
    except ValueError as error:
        return [f"{path.name}: {error}"]
    return [] if passed is case.expected else [f"{path.name}: check {case.check} gave {passed}, expected {case.expected}"]


def _passed(manifest: Manifest, spec: JsonObject, worker: WorkerProcess | None, state: JsonObject, case: CheckCase) -> bool:
    if worker and uses_worker(manifest, spec):
        reply = worker.call("check", {"state": state, "check": case.check, "params": case.params}, WORKER_TIMEOUT_S)
        return reply.get("passed") is True
    recipe = StateCheck(str(spec.get("recipe")))
    path = spec.get("path", spec.get("field"))
    named: JsonObject = {"path": path} if path is not None else {}
    return run_state_check(recipe, named | case.params, state)
