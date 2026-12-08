import re
from dataclasses import dataclass
from pathlib import Path

from jsonschema import Draft202012Validator
from pydantic import JsonValue, ValidationError

from organon.engine.grade.model import CheckOutcome, ChecksGiven, GradeResult, JsonObject, Recipe
from organon.engine.grade.recipes import grade
from organon.engine.grade.state_checks import StateCheck, run_state_check
from organon.errors import ErrorCode, Invalid, NotFound
from organon.kit.files import read_object
from organon.kit.manifest import Manifest, PluginKind, load_manifest
from organon.plugins.host import PluginHost
from organon.plugins.index_file import PluginIndex, PluginState
from organon.plugins.worker_process import WorkerError
from organon.settings import load_settings

TOOL_REF = re.compile(r"^([a-z0-9-]+)@([0-9]+)$")
CHECK_TIMEOUT_S = 5.0
CHECK_METHOD = "check"
STATE_FIELD = "state"
PASSED_MARK = "✔"
FAILED_MARK = "✘"


@dataclass(frozen=True)
class Tool:
    plugin_id: str
    version: str
    manifest: Manifest


def resolve_tool(tool_ref: str, home: Path) -> Tool:
    match = TOOL_REF.match(tool_ref)
    if match is None:
        raise Invalid(ErrorCode.SCHEMA_VIOLATION, f"tool {tool_ref!r} is not like circuit-board@1", "tool")
    index = PluginIndex(home)
    versions = index.versions(match.group(1), int(match.group(2)))
    confirmed = [entry for entry in versions if entry.state == PluginState.CONFIRMED and entry.kind == PluginKind.TOOL]
    if not confirmed:
        raise NotFound(ErrorCode.UNKNOWN_PLUGIN, f"no confirmed tool {tool_ref}", "tool")
    entry = confirmed[-1]
    return Tool(entry.plugin_id, entry.version, load_manifest(index.folder(entry)))


def validate_state(tool: Tool, state: JsonValue) -> None:
    schema = read_object(tool.manifest.folder / tool.manifest.schemas[STATE_FIELD])
    error = next(iter(sorted(Draft202012Validator(schema).iter_errors(state), key=lambda e: list(e.absolute_path))), None)
    if error is not None:
        location = ".".join(str(part) for part in [STATE_FIELD, *error.absolute_path])
        raise Invalid(ErrorCode.SCHEMA_VIOLATION, f"{location}: {error.message}", location)


def check_params(spec: JsonObject) -> JsonObject:
    return {name: value for name, value in spec.items() if name != "check"}


def recipe_results(state: JsonObject, checks: list[JsonObject], specs: JsonObject) -> list[CheckOutcome]:
    return [_recipe_outcome(state, spec, specs) for spec in checks]


def _recipe_outcome(state: JsonObject, spec: JsonObject, specs: JsonObject) -> CheckOutcome:
    name = str(spec.get("check"))
    tool_spec = specs.get(name)
    named: JsonObject = tool_spec if isinstance(tool_spec, dict) else {}
    recipe = str(named.get("recipe", name))
    path = named.get("path", named.get("field"))
    if recipe not in set(StateCheck):
        return CheckOutcome(check=name, passed=False, message=f"{name}: no recipe {recipe}")
    params = ({"path": path} if path is not None else {}) | check_params(spec)
    try:
        passed = run_state_check(StateCheck(recipe), params, state)
    except ValueError as error:
        return CheckOutcome(check=name, passed=False, message=f"{name}: {error}")
    return CheckOutcome(check=name, passed=passed, message=f"{name} {'passed' if passed else 'failed'}")


def worker_results(host: PluginHost, tool: Tool, state: JsonObject, checks: list[JsonObject]) -> list[CheckOutcome]:
    params: dict[str, JsonValue] = {"state": state, "checks": list(checks)}
    reply = host.call_worker(tool.plugin_id, tool.version, CHECK_METHOD, params, timeout_s=CHECK_TIMEOUT_S)
    try:
        results = ChecksGiven.model_validate(reply).results
    except ValidationError as error:
        raise WorkerError(ErrorCode.WORKER_BAD_REPLY, f"check reply: {error.errors()[0]['msg']}") from error
    if len(results) != len(checks):
        raise WorkerError(ErrorCode.WORKER_BAD_REPLY, f"check reply has {len(results)} results for {len(checks)} checks")
    return results


def grade_check_results(results: list[CheckOutcome]) -> GradeResult:
    answer: JsonObject = {"checks": [{"check": str(number)} for number in range(len(results))]}
    given: JsonObject = {"results": [{"check": str(number), "passed": result.passed} for number, result in enumerate(results)]}
    score = grade(Recipe.checks, {}, {}, answer, given).score
    lines = [f"{PASSED_MARK if result.passed else FAILED_MARK} {result.message or result.check}" for result in results]
    return GradeResult(score=score, feedback="\n".join(lines))


def grade_tool_state(
    host: PluginHost, tool_ref: str, state: JsonObject, checks: list[JsonObject], home: Path | None = None
) -> GradeResult:
    tool = resolve_tool(tool_ref, home or load_settings().home)
    validate_state(tool, state)
    if tool.manifest.worker:
        return grade_check_results(worker_results(host, tool, state, checks))
    specs = tool.manifest.kind_fields.get("checks")
    return grade_check_results(recipe_results(state, checks, specs if isinstance(specs, dict) else {}))
