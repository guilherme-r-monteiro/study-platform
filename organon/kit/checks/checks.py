from pathlib import Path

from pydantic import JsonValue

from organon.engine.grade.model import JsonObject
from organon.engine.grade.state_checks import StateCheck, run_state_check
from organon.errors import OrganonError
from organon.kit.checks.grade import fixture_folder, object_field
from organon.kit.checks.worker import open_worker
from organon.kit.files import FixtureUnreadable, fixture_files, read_object
from organon.kit.manifest import Manifest
from organon.kit.report import CheckResult, check_result
from organon.plugins.worker_process import WorkerProcess

CHECK_ID = "checks.fixtures_match"
CHECK_IDS = (CHECK_ID,)
CHECKS_FIXTURE_DIR = "checks"
WORKER_TIMEOUT_S = 10.0


def run(manifest: Manifest) -> list[CheckResult]:
    folder = fixture_folder(manifest, CHECKS_FIXTURE_DIR)
    files = fixture_files(folder, "*.json") if folder else []
    if not files:
        return [check_result(CHECK_ID, [f"no fixture in {manifest.text('fixtures') or 'fixtures'}/{CHECKS_FIXTURE_DIR}"])]
    specs = object_field(manifest.kind_fields, "checks")
    worker = open_worker(manifest) if manifest.worker and any(object_field(specs, name).get("worker") is True for name in specs) else None
    try:
        return [check_result(CHECK_ID, [problem for path in files for problem in _fixture_problems(specs, worker, path)])]
    finally:
        if worker:
            worker.close()


def _fixture_problems(specs: JsonObject, worker: WorkerProcess | None, path: Path) -> list[str]:
    try:
        fixture = read_object(path)
        name = str(fixture.get("check"))
        spec = object_field(specs, name)
        if not spec:
            return [f"{path.name}: check {name!r} is not in kind_fields.checks"]
        passed = _passed(spec, worker, fixture)
    except FixtureUnreadable as error:
        return [str(error)]
    except OrganonError as error:
        return [f"{path.name}: {error.message}"]
    except ValueError as error:
        return [f"{path.name}: {error}"]
    expected = fixture.get("expected")
    return [] if passed is expected else [f"{path.name}: check {name} gave {passed}, expected {expected}"]


def _passed(spec: JsonObject, worker: WorkerProcess | None, fixture: dict[str, JsonValue]) -> bool:
    state, params = object_field(fixture, "state"), object_field(fixture, "params")
    if spec.get("worker") is True and worker:
        reply = worker.call("check", {"state": state, "check": fixture.get("check"), "params": params}, WORKER_TIMEOUT_S)
        return reply.get("passed") is True
    recipe = StateCheck(str(spec.get("recipe")))
    path = spec.get("path", spec.get("field"))
    named: JsonObject = {"path": path} if path is not None else {}
    return run_state_check(recipe, named | params, state)
