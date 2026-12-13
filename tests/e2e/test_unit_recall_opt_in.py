from typing import Any

from playwright.sync_api import Page, Route, expect

from tests.e2e.study_seed import Study, corpus_url, study  # noqa: F401

LEGACY_STATE = {"enabled": False, "started_at": None, "legacy": True}
STARTED = {"seeded_units": 3, "started_at": "2026-12-07T08:00:00-03:00"}


def _stub_opt_in(page: Page) -> list[str]:
    requests: list[str] = []
    state: dict[str, Any] = dict(LEGACY_STATE)

    def read_state(route: Route) -> None:
        route.fulfill(json=state)

    def start(route: Route) -> None:
        requests.append(route.request.url)
        state["enabled"] = True
        route.fulfill(json=STARTED)

    page.route("**/api/v1/get_unit_recall_state", read_state)
    page.route("**/api/v1/start_unit_recall", start)
    return requests


def test_cancel_keeps_agenda(phone_page: Page, study: Study) -> None:  # noqa: F811
    requests = _stub_opt_in(phone_page)
    phone_page.goto(f"{study.url}/#/recall")

    phone_page.get_by_test_id("unit-recall-start").click()
    expect(phone_page.locator("dialog[open]")).to_be_visible()
    phone_page.get_by_test_id("dialog-cancel").click()

    expect(phone_page.locator("dialog[open]")).to_have_count(0)
    expect(phone_page.get_by_test_id("unit-recall-banner")).to_be_visible()
    assert requests == []


def test_confirm_starts_unit_recall(computer_page: Page, study: Study) -> None:  # noqa: F811
    requests = _stub_opt_in(computer_page)
    computer_page.goto(f"{study.url}/#/recall")

    computer_page.get_by_test_id("unit-recall-start").click()
    computer_page.get_by_test_id("dialog-confirm").click()

    expect(computer_page.get_by_test_id("unit-recall-banner")).to_have_count(0)
    assert len(requests) == 1
