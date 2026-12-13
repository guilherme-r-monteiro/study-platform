from datetime import date, timedelta
from typing import Any

from playwright.sync_api import Page, expect

from tests.e2e.api_stub import ApiStub

DAY_COUNT = 14
FIRST_DAY = date(2026, 12, 15)
INSTALL_COMMAND = 'pip install -e ".[optimizer]"'


def _day(offset: int) -> dict[str, Any]:
    return {
        "day": (FIRST_DAY + timedelta(days=offset)).isoformat(),
        "available_minutes": 30.0,
        "planned_minutes": 15.0,
        "tasks": [
            {
                "task_kind": "item_review",
                "ref_id": "r1",
                "unit_id": "unit-one",
                "minutes": 10.0,
                "reason": {},
            },
            {
                "task_kind": "new_unit",
                "ref_id": "u2",
                "unit_id": "unit-two",
                "minutes": 5.0,
                "reason": {},
            },
        ],
    }


def _roadmap(**changes: Any) -> dict[str, Any]:
    base = {
        "computed_at": "2026-12-15T07:00:00-03:00",
        "retention": 0.9,
        "extra_minutes_next_retention": 2.5,
        "days": [_day(offset) for offset in range(DAY_COUNT)],
        "deadline": None,
        "param_note": None,
    }
    return {**base, **changes}


def _time_details() -> dict[str, Any]:
    return {
        "days": [
            {"day": f"2026-12-{day:02d}", "target_minutes": 30, "actual_minutes": 15}
            for day in range(1, 15)
        ]
    }


def _open(page: Page, base_url: str, roadmap: dict[str, Any]) -> ApiStub:
    stub = ApiStub(page, {"get_roadmap": roadmap, "get_time_details": _time_details()})
    page.goto(f"{base_url}/#/plan")
    return stub


def test_shows_14_days_with_tasks(computer_page: Page, base_url: str) -> None:
    stub = _open(computer_page, base_url, _roadmap())

    days = computer_page.get_by_test_id("roadmap-day")
    expect(days).to_have_count(DAY_COUNT)
    expect(days.first).to_have_attribute("data-planned", "15.0")
    expect(days.first).to_have_attribute("data-available", "30.0")
    expect(days.first.get_by_test_id("roadmap-task")).to_have_count(2)
    expect(computer_page.get_by_test_id("time-day")).to_have_count(DAY_COUNT)
    assert stub.bodies("get_roadmap") == [{"subject_id": "s1", "path_id": "p1"}]


def test_no_alert_without_deadline(computer_page: Page, base_url: str) -> None:
    _open(computer_page, base_url, _roadmap())

    expect(computer_page.get_by_test_id("roadmap-day")).to_have_count(DAY_COUNT)
    expect(computer_page.get_by_role("alert")).to_have_count(0)
    expect(computer_page.get_by_test_id("deadline-status")).to_have_count(0)


def test_warning_shows_needed_minutes(computer_page: Page, base_url: str) -> None:
    deadline = {
        "date": "2027-02-13",
        "need_minutes": 6.2,
        "actual_mean_minutes": 2.0,
        "warning": True,
    }
    _open(computer_page, base_url, _roadmap(deadline=deadline))

    alert = computer_page.get_by_role("alert")
    expect(alert).to_have_count(1)
    expect(alert).to_contain_text("7 minutes per day")
    expect(computer_page.get_by_test_id("deadline-warning")).to_have_attribute(
        "data-need", "6.2"
    )


def test_status_without_warning(computer_page: Page, base_url: str) -> None:
    deadline = {
        "date": "2027-02-13",
        "need_minutes": 4.0,
        "actual_mean_minutes": 15.0,
        "warning": False,
    }
    _open(computer_page, base_url, _roadmap(deadline=deadline))

    expect(computer_page.get_by_test_id("deadline-status")).to_contain_text(
        "On track for 2027-02-13"
    )
    expect(computer_page.get_by_role("alert")).to_have_count(0)


def test_param_note_shows_command(computer_page: Page, base_url: str) -> None:
    note = {"reason": "default", "review_count": 3, "install_command": INSTALL_COMMAND}
    _open(computer_page, base_url, _roadmap(param_note=note))

    expect(computer_page.get_by_test_id("param-note")).to_contain_text(INSTALL_COMMAND)
    expect(computer_page.get_by_test_id("retention")).to_contain_text(
        "Retention target 90% +2.5 min per day for 91%"
    )


def test_fits_360_pixels(phone_page: Page, base_url: str) -> None:
    _open(phone_page, base_url, _roadmap())

    expect(phone_page.get_by_test_id("roadmap-day")).to_have_count(DAY_COUNT)
    assert phone_page.evaluate("() => document.documentElement.scrollWidth") <= 360
