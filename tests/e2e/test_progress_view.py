from typing import Any

from playwright.sync_api import Page, expect

from tests.e2e.api_stub import ApiStub

ZERO_COUNT = {"answered": 0, "correct": 0}
WEEKS = [
    {"week": "2026-W50", "answered": 4, "correct": 2, "score": 0.5},
    {"week": "2026-W51", "answered": 3, "correct": 3, "score": 1.0},
    {"week": "2026-W52", "answered": 3, "correct": 2, "score": 0.667},
]


def _part(kind: str, title: str, deadline: float | None) -> dict[str, Any]:
    return {
        "part_id": title,
        "kind": kind,
        "title": title,
        "weeks": WEEKS,
        "retention_today": 0.912,
        "retention_deadline": deadline,
        "calibration": {"sure": {"answered": 5, "correct": 4}, "not_sure": {"answered": 2, "correct": 1}},
    }


def _responses(deadline: float | None) -> dict[str, Any]:
    return {
        "get_progress": {"parts": [_part("unit", "Unit B", None), _part("path", "Spanish", deadline)]},
        "get_weak_points": {"items": [{"item_id": "i9", "wrong": 3, "answered": 4}]},
    }


def test_parts_and_weeks_from_response(computer_page: Page, base_url: str) -> None:
    stub = ApiStub(computer_page, _responses(0.8))

    computer_page.goto(f"{base_url}/#/progress")

    parts = computer_page.get_by_test_id("progress-part")
    expect(parts).to_have_count(2)
    expect(parts.first).to_contain_text("Spanish")
    table = parts.first.get_by_test_id("progress-week-table")
    for text in ["2026-W50", "50.0%", "2026-W51", "100.0%", "2026-W52", "66.7%"]:
        expect(table).to_contain_text(text)
    expect(parts.first.get_by_test_id("progress-retention-today")).to_contain_text("91.2%")
    expect(parts.first.get_by_test_id("progress-retention-deadline")).to_contain_text("80.0%")
    expect(parts.first.get_by_test_id("progress-calibration-sure")).to_contain_text("Sure: 4 of 5 correct (80.0%)")
    expect(parts.first.get_by_test_id("progress-calibration-not-sure")).to_contain_text("Not sure: 1 of 2")
    expect(parts.first.get_by_test_id("progress-weak").locator("a")).to_have_attribute("href", "#/history/item/i9")
    assert stub.bodies("get_progress") == [{"subject_id": "s1", "path_id": "p1"}]


def test_deadline_value_only_with_deadline(computer_page: Page, base_url: str) -> None:
    ApiStub(computer_page, _responses(None))

    computer_page.goto(f"{base_url}/#/progress")

    expect(computer_page.get_by_test_id("progress-retention-today").first).to_be_visible()
    expect(computer_page.get_by_test_id("progress-retention-deadline")).to_have_count(0)
