from typing import Any

from playwright.sync_api import Page, expect

from tests.e2e.study_seed import Study, corpus_url, current_frame, study_items, wait_ready  # noqa: F401
from tests.integration.item_seeds import PATH_ID

QUOTE = "En un lugar de la Mancha"
RUNNER_LOAD_MS = 60000
RUN_GRACE_MS = 3000
SOLUTION = "def total(xs): return sum(xs)"
LOOP_LIMIT_MS = 2000
NETWORK_URL = "https://example.org"
LOCAL_SCHEMES = ("data:", "blob:", "about:")
TOTAL_TESTS = [
    {"name": "empty list", "code": "assert total([]) == 0", "hidden": False},
    {"name": "three numbers", "code": "assert total([1, 2, 3]) == 6", "hidden": False},
    {"name": "negative numbers", "code": "assert total([-1, 1]) == 0", "hidden": True},
]


def _item(study: Study, starter: str, tests: list[dict[str, Any]], time_ms: int) -> str:
    seeded = study.seeded
    for plugin_id in ("python-wasm", "code-exercise"):
        body = {"subject_id": seeded.subject_id, "path_id": PATH_ID, "plugin_id": plugin_id, "major": 1}
        study.call("enable_plugin", body)
    item = {
        "type": "code-exercise@1",
        "unit_id": seeded.leaves[0],
        "body": {"prompt": "Write `total(xs)`.", "language": "python", "starter_files": {"solution.py": starter}, "entry": "solution.py"},
        "answer": {"tests": tests, "limits": {"time_ms": time_ms, "memory_mb": 64}},
        "citations": [{"passage_id": seeded.passages[0], "quote": QUOTE}],
    }
    return study.call("add_items", {"subject_id": seeded.subject_id, "path_id": PATH_ID, "items": [item]})["item_ids"][0]


def _open(page: Page, study: Study, item_id: str) -> Any:
    page.goto(f"{study.url}/#/item/{item_id}")
    wait_ready(page)
    return current_frame(page)


def test_run_shows_each_visible_test(phone_page: Page, study_items: Study) -> None:  # noqa: F811
    item_id = _item(study_items, "def total(xs):\n    pass\n", TOTAL_TESTS, 3000)
    frame = _open(phone_page, study_items, item_id)
    frame.get_by_test_id("code-editor").locator(".cm-content").fill(SOLUTION)
    frame.get_by_test_id("run").click()
    expect(frame.get_by_test_id("run-done")).to_be_visible(timeout=RUNNER_LOAD_MS)
    rows = frame.get_by_test_id("test-result")
    expect(rows).to_have_count(2)
    expect(frame.locator("[data-testid=test-result][data-passed=true]")).to_have_count(2)
    frame.get_by_test_id("submit").click()
    expect(frame.get_by_test_id("hidden-count")).to_have_text("Hidden tests: 1 of 1 passed.", timeout=RUNNER_LOAD_MS)


def test_wrong_solution_shows_messages(phone_page: Page, study_items: Study) -> None:  # noqa: F811
    item_id = _item(study_items, "def total(xs):\n    pass\n", TOTAL_TESTS, 3000)
    frame = _open(phone_page, study_items, item_id)
    frame.get_by_test_id("run").click()
    expect(frame.get_by_test_id("run-done")).to_be_visible(timeout=RUNNER_LOAD_MS)
    failed = frame.locator("[data-testid=test-result][data-passed=false]")
    expect(failed).to_have_count(2)
    expect(failed.first.locator(".message")).not_to_be_empty()


def test_endless_loop_times_out(phone_page: Page, study_items: Study) -> None:  # noqa: F811
    loop = "def total(xs):\n    while True:\n        pass\n"
    tests = [{"name": "returns", "code": "assert total([1]) == 1", "hidden": False}]
    item_id = _item(study_items, loop, tests, LOOP_LIMIT_MS)
    frame = _open(phone_page, study_items, item_id)
    frame.get_by_test_id("run").click()
    expect(frame.get_by_test_id("run-timeout")).to_be_visible(timeout=RUNNER_LOAD_MS + LOOP_LIMIT_MS + RUN_GRACE_MS)
    expect(frame.locator("[data-testid=test-result][data-passed=false]")).to_have_count(1)
    phone_page.get_by_test_id("item-prompt").scroll_into_view_if_needed()
    expect(phone_page.get_by_test_id("item-prompt")).to_be_visible()


def test_network_call_fails(phone_page: Page, study_items: Study) -> None:  # noqa: F811
    fetch = f"import urllib.request\n\ndef fetch():\n    return urllib.request.urlopen('{NETWORK_URL}').status\n"
    tests = [{"name": "fetch works", "code": "assert fetch() == 200", "hidden": False}]
    item_id = _item(study_items, fetch, tests, 3000)
    outside: list[str] = []
    phone_page.on(
        "request",
        lambda request: outside.append(request.url)
        if not request.url.startswith((study_items.url, *LOCAL_SCHEMES))
        else None,
    )
    frame = _open(phone_page, study_items, item_id)
    frame.get_by_test_id("run").click()
    expect(frame.get_by_test_id("run-done")).to_be_visible(timeout=RUNNER_LOAD_MS)
    failed = frame.locator("[data-testid=test-result][data-passed=false]")
    expect(failed).to_have_count(1)
    expect(failed.locator(".message")).not_to_be_empty()
    assert outside == []
