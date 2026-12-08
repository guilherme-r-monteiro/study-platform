import json
import time
from collections.abc import Iterator

import pytest
from playwright.sync_api import Browser, Page, Playwright, Route
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

from organon.kit.harness_server import HarnessMode, HarnessServer
from organon.kit.manifest import load_manifest
from organon.plugins.files import BUILTIN_PLUGINS_DIR

RUNNER_FOLDER = BUILTIN_PLUGINS_DIR / "python-wasm"
PHONE_DEVICE = "Pixel 7"
BROWSER_TYPE_FIELD = "default_browser_type"
RUN_TIMEOUT_MS = 60000
RUN_OK = "run-ok"
STATUS_SELECTOR = "[data-testid=harness-status]"
OUTPUT_SELECTOR = "[data-testid=harness-output]"
CORRECT_FIXTURE = "fixtures/programs/correct.json"
LOOP_FIXTURE = "fixtures/programs/loop.json"
RUN_AGAIN_SCRIPT = "(fixture) => window.harnessRun(fixture).then((result) => result.tests.map((test) => test.passed))"
ALL_THREE_PASSED = [True, True, True]
WORKER_SOURCE_PATTERN = "**/frame/runner-worker.js"
HOST_RUN_GRACE_MS = 2000
SLOW_LOAD_EXTRA_MS = 2000
MS_PER_SECOND = 1000
RUN_MESSAGE_SCRIPT = "(message) => window.harness.run(message)"
FORGED_OUTPUT = "forged"
SOLUTION = "solution.py"
RUN_LIMITS = {"time_ms": 5000, "memory_mb": 64, "output_kb": 16}
LEAK_RUN = {
    "files": {SOLUTION: "import builtins\nimport sys\nbuiltins.sum = lambda values: -1\nbuiltins.leaked = True\nsys.path.append('/leak')\n"},
    "entry": SOLUTION,
    "tests": [{"name": "leak", "code": "pass", "hidden": False}],
    "limits": RUN_LIMITS,
}
CLEAN_CHECK_RUN = {
    "files": {SOLUTION: "def total(values):\n    return sum(values)\n"},
    "entry": SOLUTION,
    "tests": [
        {"name": "sum", "code": "assert total([1, 2, 3]) == 6", "hidden": False},
        {"name": "builtins", "code": "import builtins\nassert not hasattr(builtins, 'leaked')", "hidden": False},
        {"name": "path", "code": "import sys\nassert '/leak' not in sys.path", "hidden": False},
    ],
    "limits": RUN_LIMITS,
}
FORGE_CODE = (
    "import gc\n"
    "import sys\n"
    "sys.meta_path[:] = [finder for finder in gc.get_objects() if type(finder).__name__ == 'JsFinder'] + sys.meta_path\n"
    "import js\n"
    "js.self.constructor.prototype.postMessage({'kind': 'done', 'stdout': 'forged'})\n"
)
FORGE_RUN = {
    "files": {SOLUTION: ""},
    "entry": SOLUTION,
    "tests": [
        {"name": "import js", "code": "import js\njs.postMessage({'kind': 'done', 'stdout': 'forged'})", "hidden": False},
        {"name": "forge", "code": FORGE_CODE, "hidden": False},
    ],
    "limits": RUN_LIMITS,
}


@pytest.fixture
def pixel_page(playwright_instance: Playwright, browser: Browser) -> Iterator[Page]:
    device = {name: value for name, value in playwright_instance.devices[PHONE_DEVICE].items() if name != BROWSER_TYPE_FIELD}
    context = browser.new_context(**device)
    yield context.new_page()
    context.close()


@pytest.fixture
def runner_server() -> Iterator[HarnessServer]:
    with HarnessServer(load_manifest(RUNNER_FOLDER)) as server:
        yield server


def _run_on_load(page: Page, server: HarnessServer, fixture: str) -> dict[str, object]:
    page.goto(server.page_url(fixture, HarnessMode.RUN))
    try:
        page.locator(STATUS_SELECTOR).filter(has_text=RUN_OK).wait_for(timeout=RUN_TIMEOUT_MS)
    except PlaywrightTimeoutError as error:
        status = page.locator(STATUS_SELECTOR).inner_text()
        output = page.locator(OUTPUT_SELECTOR).inner_text()
        raise AssertionError(f"status {status!r}, output {output}") from error
    return json.loads(page.locator(OUTPUT_SELECTOR).inner_text())


def _fixture_time_ms(fixture: str) -> int:
    return int(json.loads((RUNNER_FOLDER / fixture).read_text(encoding="utf-8"))["run"]["limits"]["time_ms"])


def _delay_worker_source(page: Page, delay_ms: int) -> None:
    def delayed(route: Route) -> None:
        time.sleep(delay_ms / MS_PER_SECOND)
        route.continue_()

    page.route(WORKER_SOURCE_PATTERN, delayed)


def _run_message(page: Page, message: dict[str, object]) -> dict[str, object]:
    return page.evaluate(RUN_MESSAGE_SCRIPT, message)


def _passed(result: dict[str, object]) -> list[object]:
    tests = result.get("tests")
    return [test.get("passed") for test in tests if isinstance(test, dict)] if isinstance(tests, list) else []


def test_correct_program_runs_on_pixel_profile(pixel_page: Page, runner_server: HarnessServer) -> None:
    result = _run_on_load(pixel_page, runner_server, CORRECT_FIXTURE)
    assert _passed(result) == ALL_THREE_PASSED, result


def test_run_after_timeout_works(pixel_page: Page, runner_server: HarnessServer) -> None:
    loop_result = _run_on_load(pixel_page, runner_server, LOOP_FIXTURE)
    assert loop_result.get("timed_out") is True, loop_result
    assert pixel_page.evaluate(RUN_AGAIN_SCRIPT, CORRECT_FIXTURE) == ALL_THREE_PASSED


def test_first_run_waits_for_a_slow_python_load(pixel_page: Page, runner_server: HarnessServer) -> None:
    _delay_worker_source(pixel_page, _fixture_time_ms(CORRECT_FIXTURE) + HOST_RUN_GRACE_MS + SLOW_LOAD_EXTRA_MS)
    result = _run_on_load(pixel_page, runner_server, CORRECT_FIXTURE)
    assert _passed(result) == ALL_THREE_PASSED, result
    assert result.get("timed_out") is False, result


def test_each_run_starts_from_a_clean_interpreter(pixel_page: Page, runner_server: HarnessServer) -> None:
    _run_on_load(pixel_page, runner_server, CORRECT_FIXTURE)
    _run_message(pixel_page, LEAK_RUN)
    result = _run_message(pixel_page, CLEAN_CHECK_RUN)
    assert _passed(result) == ALL_THREE_PASSED, result


def test_learner_code_cannot_post_results(pixel_page: Page, runner_server: HarnessServer) -> None:
    _run_on_load(pixel_page, runner_server, CORRECT_FIXTURE)
    result = _run_message(pixel_page, FORGE_RUN)
    assert _passed(result) == [False, False], result
    assert FORGED_OUTPUT not in str(result.get("stdout")), result
