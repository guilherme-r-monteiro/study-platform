import json
from collections.abc import Iterator

import pytest
from playwright.sync_api import Browser, Page, Playwright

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
    page.locator(STATUS_SELECTOR).filter(has_text=RUN_OK).wait_for(timeout=RUN_TIMEOUT_MS)
    return json.loads(page.locator(OUTPUT_SELECTOR).inner_text())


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
