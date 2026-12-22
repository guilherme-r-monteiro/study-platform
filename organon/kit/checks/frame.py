from collections.abc import Callable
from pathlib import Path

from jsonschema import Draft202012Validator
from playwright.sync_api import Error as PlaywrightError
from pydantic import JsonValue

from organon.kit.checks.grade import fixture_folder
from organon.kit.files import FixtureUnreadable, fixture_files, inside_folder, read_json, read_object, schema_problems
from organon.kit.harness_server import ChromiumMissing, HarnessSession, harness_session, in_own_thread
from organon.kit.manifest import Manifest, PluginKind
from organon.kit.report import CheckResult, check_result

READY_ID = "frame.ready_3s"
ROUND_TRIP_ID = "frame.round_trip"
NO_NETWORK_ID = "frame.no_network"
FITS_ID = "frame.fits_360"
CHECK_IDS = (READY_ID, ROUND_TRIP_ID, NO_NETWORK_ID, FITS_ID)
READY_STATUS = "ready"
NARROW_BOX_PX = 360
FIXTURE_DIRS = {
    PluginKind.ITEM_TYPE: "bodies",
    PluginKind.TOOL: "states",
    PluginKind.RENDERER: "blocks",
    PluginKind.CODE_RUNNER: "programs",
}
RUNNER_LIMITS_FIXTURE = "correct.json"
MESSAGE_WAIT_MS = 3000
RENDER_MESSAGE_SCRIPT = "() => window.harness.messages.some((m) => m.type === 'resize' || m.type === 'error')"
MESSAGES_SCRIPT = "() => window.harness.messages"
NARROW_BOX_SCRIPT = f"""() => {{
  const box = document.querySelector('[data-testid=frame-box]');
  box.style.boxSizing = 'content-box';
  box.style.maxWidth = 'none';
  box.style.width = '{NARROW_BOX_PX}px';
}}"""
SCROLL_WIDTH_SCRIPT = "() => document.documentElement.scrollWidth"
OVERFLOW_SCRIPT = "() => getComputedStyle(document.documentElement).overflowX"

FixtureCheck = Callable[[Manifest, HarnessSession, Path], list[str]]


def run(manifest: Manifest) -> list[CheckResult]:
    return in_own_thread(lambda: _run_in_browser(manifest))


def _run_in_browser(manifest: Manifest) -> list[CheckResult]:
    try:
        with harness_session(manifest) as session:
            return _frame_checks(manifest, session)
    except ChromiumMissing as error:
        return [check_result(check_id, [str(error)]) for check_id in CHECK_IDS]


def frame_fixtures(manifest: Manifest) -> list[Path]:
    kind = manifest.kind
    folder = fixture_folder(manifest, FIXTURE_DIRS[kind]) if kind in FIXTURE_DIRS else None
    files = fixture_files(folder, "*.json") if folder else []
    if kind == PluginKind.CODE_RUNNER:
        return [path for path in files if path.name == RUNNER_LIMITS_FIXTURE]
    return files


def relative_fixture(manifest: Manifest, path: Path) -> str:
    return path.resolve().relative_to(manifest.folder.resolve()).as_posix()


def _frame_checks(manifest: Manifest, session: HarnessSession) -> list[CheckResult]:
    fixtures = frame_fixtures(manifest)
    first = relative_fixture(manifest, fixtures[0]) if fixtures else ""
    status = _open(session, first)
    if status != READY_STATUS:
        problem = f"the frame did not become ready: {status}"
        return [check_result(READY_ID, [problem]), *[check_result(check_id, [problem]) for check_id in CHECK_IDS[1:]]]
    round_trip = _round_trip_problems(manifest, session, fixtures)
    fits = _fits_problems(manifest, session)
    session.settle()
    leaks = session.leaks()
    return [
        check_result(READY_ID, []),
        check_result(ROUND_TRIP_ID, round_trip),
        check_result(NO_NETWORK_ID, [f"request outside the plugin folder: {url}" for url in leaks]),
        check_result(FITS_ID, fits),
    ]


def _open(session: HarnessSession, fixture: str) -> str:
    try:
        return session.open(fixture)
    except PlaywrightError as error:
        return f"error: {str(error).splitlines()[0]}; {session.diagnostics()}"


def _round_trip_problems(manifest: Manifest, session: HarnessSession, fixtures: list[Path]) -> list[str]:
    kind = manifest.kind
    if kind not in ROUND_TRIPS:
        return [f"kind {manifest.text('kind')!r} has no frame"]
    if not fixtures:
        return [f"no fixture in {manifest.text('fixtures') or 'fixtures'}/{FIXTURE_DIRS[kind]}"]
    return [problem for path in fixtures for problem in _fixture_round_trip(manifest, session, path, ROUND_TRIPS[kind])]


def _fixture_round_trip(manifest: Manifest, session: HarnessSession, path: Path, check: FixtureCheck) -> list[str]:
    status = _open(session, relative_fixture(manifest, path))
    if status != READY_STATUS:
        return [f"{path.name}: the frame did not become ready: {status}"]
    try:
        return [f"{path.name}: {problem}" for problem in check(manifest, session, path)]
    except (PlaywrightError, FixtureUnreadable) as error:
        return [f"{path.name}: {str(error).splitlines()[0]}"]


def _get_state(session: HarnessSession) -> JsonValue:
    return session.evaluate("() => window.harness.getState()")  # type: ignore[return-value]


def _item_round_trip(manifest: Manifest, session: HarnessSession, path: Path) -> list[str]:
    schema_path = inside_folder(manifest.folder, manifest.schemas.get("input", ""))
    if schema_path is None or not schema_path.is_file():
        return ["the manifest names no readable input schema"]
    validator = Draft202012Validator(read_object(schema_path))
    return schema_problems(validator, _get_state(session), "input")


def _tool_round_trip(manifest: Manifest, session: HarnessSession, path: Path) -> list[str]:
    expected = read_json(path)
    state = _get_state(session)
    return [] if state == expected else [f"get_state gave {state}, expected the fixture {expected}"]


def _renderer_round_trip(manifest: Manifest, session: HarnessSession, path: Path) -> list[str]:
    session.page.wait_for_function(RENDER_MESSAGE_SCRIPT, timeout=MESSAGE_WAIT_MS)
    return _message_problems(session.evaluate(MESSAGES_SCRIPT), require_resize=True)


def _runner_round_trip(manifest: Manifest, session: HarnessSession, path: Path) -> list[str]:
    state = _get_state(session)
    problems = [] if state == {} else [f"get_state gave {state}, expected {{}}"]
    return problems + _message_problems(session.evaluate(MESSAGES_SCRIPT), require_resize=False)


def _message_problems(messages: object, require_resize: bool) -> list[str]:
    entries = [entry for entry in messages if isinstance(entry, dict)] if isinstance(messages, list) else []
    errors = [f"the frame sent error {entry.get('value')}" for entry in entries if entry.get("type") == "error"]
    sizes = [entry.get("value") for entry in entries if entry.get("type") == "resize"]
    heights = [size.get("content_height") for size in sizes if isinstance(size, dict)]
    has_height = any(isinstance(height, int | float) and height > 0 for height in heights)
    missing = ["no resize message with a height above 0"] if require_resize and not has_height else []
    return errors + missing


def _fits_problems(manifest: Manifest, session: HarnessSession) -> list[str]:
    try:
        session.evaluate(NARROW_BOX_SCRIPT)
        session.settle()
        width = session.frame_evaluate(SCROLL_WIDTH_SCRIPT)
        overflow = session.frame_evaluate(OVERFLOW_SCRIPT)
    except PlaywrightError as error:
        return [str(error).splitlines()[0]]
    if isinstance(width, int | float) and width <= NARROW_BOX_PX:
        return []
    if manifest.kind_fields.get("wide") is True and overflow == "auto":
        return []
    return [f"the frame document is {width} px wide in a {NARROW_BOX_PX} px box; set kind_fields.wide and overflow-x: auto on the root to scroll"]


ROUND_TRIPS: dict[PluginKind, FixtureCheck] = {
    PluginKind.ITEM_TYPE: _item_round_trip,
    PluginKind.TOOL: _tool_round_trip,
    PluginKind.RENDERER: _renderer_round_trip,
    PluginKind.CODE_RUNNER: _runner_round_trip,
}
