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
WRONG_FIXTURE = "fixtures/programs/wrong.json"
FRAME_READY = "ready"
PYTHON_LOAD_PATTERN = "**/pyodide/pyodide.asm.wasm"
PYTHON_LOAD_DELAY_MS = 3000
SPARE_WORKERS = 3
UNROUTE_IGNORE_ERRORS = "ignoreErrors"
BURST_SCRIPT = (
    "async (messages) => { const timings = []; for (const message of messages) { const started = performance.now(); "
    "const result = await window.harness.run(message); "
    "timings.push({ ms: performance.now() - started, timed_out: result.timed_out, passed: result.tests.map((test) => test.passed) }); } "
    "return timings; }"
)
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
LEAK_SOLUTION = (
    "import __main__\n"
    "import builtins\n"
    "import json\n"
    "import os\n"
    "import sys\n"
    "__main__.run_test = lambda *values: {'name': 'patched', 'passed': True, 'message': ''}\n"
    "builtins.sum = lambda values: -1\n"
    "builtins.leaked = True\n"
    "os.LEAK = 1\n"
    "os.environ['LEAK'] = '1'\n"
    "json.dumps = lambda *values, **options: 'patched'\n"
    "sys.setrecursionlimit(60)\n"
    "sys.path.append('/leak')\n"
)
LEAK_RUN = {
    "files": {SOLUTION: LEAK_SOLUTION},
    "entry": SOLUTION,
    "tests": [{"name": "leak", "code": "pass", "hidden": False}],
    "limits": RUN_LIMITS,
}
CLEAN_CHECKS = {
    "sum": "assert total([1, 2, 3]) == 6",
    "builtins": "import builtins\nassert not hasattr(builtins, 'leaked')",
    "path": "import sys\nassert '/leak' not in sys.path",
    "module attribute": "import os\nassert not hasattr(os, 'LEAK')",
    "environment": "import os\nassert 'LEAK' not in os.environ",
    "json": "import json\nassert json.dumps(1) == '1'",
    "recursion limit": "import sys\nassert sys.getrecursionlimit() > 60",
}
CLEAN_CHECK_RUN = {
    "files": {SOLUTION: "def total(values):\n    return sum(values)\n"},
    "entry": SOLUTION,
    "tests": [{"name": name, "code": code, "hidden": False} for name, code in CLEAN_CHECKS.items()],
    "limits": RUN_LIMITS,
}
WRONG_TOTAL = "\ndef total(values):\n    return 99\n"
HIDDEN_CODE = "assert total([-1, -2]) == -3"
TOTAL_TESTS = [
    {"name": "empty list", "code": "assert total([]) == 0", "hidden": False},
    {"name": "three numbers", "code": "assert total([1, 2, 3]) == 6", "hidden": False},
    {"name": "negative numbers", "code": HIDDEN_CODE, "hidden": True},
]
ALL_FAILED = [False, False, False]
DRIVER_REACH = {
    "main tests": "import __main__\nfor test in __main__.CURRENT['message']['tests']:\n    test['code'] = 'pass'\n",
    "frame test": "import sys\nsys._getframe(1).f_locals['test']['code'] = 'pass'\n",
    "builtins exec": "import builtins\nbuiltins.exec = lambda code, *values: None\n",
    "hidden test": "import __main__\nprint(__main__.CURRENT['message']['tests'][2]['code'])\n",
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


def _wrong_total_run(prelude: str) -> dict[str, object]:
    return {"files": {SOLUTION: prelude + WRONG_TOTAL}, "entry": SOLUTION, "tests": TOTAL_TESTS, "limits": RUN_LIMITS}


def test_a_run_cannot_change_the_next_run(pixel_page: Page, runner_server: HarnessServer) -> None:
    _run_on_load(pixel_page, runner_server, CORRECT_FIXTURE)
    _run_message(pixel_page, LEAK_RUN)
    wrong = _run_message(pixel_page, _wrong_total_run(""))
    assert _passed(wrong) == ALL_FAILED, wrong
    _run_message(pixel_page, LEAK_RUN)
    clean = _run_message(pixel_page, CLEAN_CHECK_RUN)
    assert _passed(clean) == [True] * len(CLEAN_CHECKS), clean


@pytest.mark.parametrize("prelude", DRIVER_REACH.values(), ids=DRIVER_REACH.keys())
def test_learner_code_does_not_reach_the_driver(pixel_page: Page, runner_server: HarnessServer, prelude: str) -> None:
    _run_on_load(pixel_page, runner_server, CORRECT_FIXTURE)
    result = _run_message(pixel_page, _wrong_total_run(prelude))
    assert _passed(result) == ALL_FAILED, result
    assert HIDDEN_CODE not in str(result.get("stdout")), result


def test_learner_code_cannot_post_results(pixel_page: Page, runner_server: HarnessServer) -> None:
    _run_on_load(pixel_page, runner_server, CORRECT_FIXTURE)
    result = _run_message(pixel_page, FORGE_RUN)
    assert _passed(result) == [False, False], result
    assert FORGED_OUTPUT not in str(result.get("stdout")), result


def _fixture_run(fixture: str) -> dict[str, object]:
    return dict(json.loads((RUNNER_FOLDER / fixture).read_text(encoding="utf-8"))["run"])


@pytest.fixture
def slow_python_loads(pixel_page: Page) -> Iterator[list[str]]:
    delayed_urls: list[str] = []

    def delayed(route: Route) -> None:
        delayed_urls.append(route.request.url)
        pixel_page.wait_for_timeout(PYTHON_LOAD_DELAY_MS)
        route.continue_()

    pixel_page.context.route(PYTHON_LOAD_PATTERN, delayed)
    yield delayed_urls
    pixel_page.context.unroute_all(behavior=UNROUTE_IGNORE_ERRORS)


def _open_frame(page: Page, server: HarnessServer) -> None:
    page.goto(server.page_url(CORRECT_FIXTURE, HarnessMode.FRAME))
    page.locator(STATUS_SELECTOR).filter(has_text=FRAME_READY).wait_for(timeout=RUN_TIMEOUT_MS)


def _burst(page: Page, fixtures: list[str]) -> list[dict[str, object]]:
    return page.evaluate(BURST_SCRIPT, [_fixture_run(fixture) for fixture in fixtures])


def test_back_to_back_runs_do_not_wait_for_a_python_load(pixel_page: Page, runner_server: HarnessServer, slow_python_loads: list[str]) -> None:
    _open_frame(pixel_page, runner_server)
    correct, wrong, loop = _burst(pixel_page, [CORRECT_FIXTURE, WRONG_FIXTURE, LOOP_FIXTURE])
    assert slow_python_loads, "the Python load was not delayed"
    assert correct["passed"] == ALL_THREE_PASSED, correct
    assert False in wrong["passed"], wrong
    assert loop["timed_out"] is True, loop
    assert loop["ms"] <= _fixture_time_ms(LOOP_FIXTURE) + HOST_RUN_GRACE_MS, loop


def test_a_run_that_waits_for_a_load_keeps_its_time_limit(pixel_page: Page, runner_server: HarnessServer, slow_python_loads: list[str]) -> None:
    _open_frame(pixel_page, runner_server)
    timings = _burst(pixel_page, [CORRECT_FIXTURE] * (SPARE_WORKERS + 2))
    assert slow_python_loads, "the Python load was not delayed"
    assert [timing["passed"] for timing in timings] == [ALL_THREE_PASSED] * len(timings), timings
    assert [timing["timed_out"] for timing in timings] == [False] * len(timings), timings
