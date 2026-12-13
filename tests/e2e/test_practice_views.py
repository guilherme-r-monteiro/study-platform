from typing import Any

from playwright.sync_api import Page, expect

from tests.e2e.api_stub import ApiStub

TASK_ID = "i-task"
SPEED_TARGET = 120
MANY_POINTS = 31
FRAME_URL = "/plugins/practice-task/1.0.0/frame/index.html"


def _task() -> dict[str, Any]:
    return {
        "item_id": TASK_ID,
        "unit_id": "u1",
        "title": "Lea en voz alta.",
        "minutes": 10,
        "metrics": [
            {"name": "speed", "label": "Velocidad", "unit": "wpm", "target": SPEED_TARGET, "direction": "higher"},
            {"name": "errors", "label": "Errores", "unit": "count", "target": 2, "direction": "lower"},
        ],
        "last_at": "2026-12-21T19:00:00-03:00",
    }


def _points(values: list[float]) -> list[dict[str, Any]]:
    return [
        {"at": f"2026-11-{day:02d}T19:00:00-03:00", "session_id": f"s{day}", "input_id": f"in{day}", "value": value}
        for day, value in enumerate(values, start=1)
    ]


def _series(speed: list[float], errors: list[float]) -> dict[str, Any]:
    metrics = _task()["metrics"]
    return {"metrics": [{**metrics[0], "points": _points(speed)}, {**metrics[1], "points": _points(errors)}]}


def _responses(speed: list[float], errors: list[float]) -> dict[str, Any]:
    return {
        "get_progress": {"parts": []},
        "get_weak_points": {"items": []},
        "list_practice_tasks": {"tasks": [_task()]},
        "get_metric_series": _series(speed, errors),
    }


def test_chart_has_target_line(computer_page: Page, base_url: str) -> None:
    ApiStub(computer_page, _responses([95, 110, 125], [6, 3, 2]))

    computer_page.goto(f"{base_url}/#/progress")

    chart = computer_page.get_by_test_id(f"metric-chart-{TASK_ID}-speed")
    expect(chart).to_be_visible()
    expect(chart.locator("path")).to_have_count(1)
    expect(chart.locator("line[data-target-line]")).to_have_count(1)
    expect(chart.locator("line[data-target-line]")).to_have_attribute("stroke-dasharray", "6 4")
    expect(chart.locator("text.axis-label")).to_have_text("Velocidad (wpm)")


def test_table_lists_each_value_for_screen_readers(computer_page: Page, base_url: str) -> None:
    ApiStub(computer_page, _responses([95, 110, 125], [6, 3, 2]))

    computer_page.goto(f"{base_url}/#/progress")

    rows = computer_page.get_by_test_id(f"metric-table-{TASK_ID}-speed").locator("tbody tr")
    expect(rows).to_have_count(3)
    expect(rows.first).to_contain_text("95 wpm")
    expect(computer_page.get_by_test_id(f"metric-table-{TASK_ID}-errors").locator("tbody tr")).to_have_count(3)


def test_progress_without_practice_tasks_has_no_block(computer_page: Page, base_url: str) -> None:
    stub = ApiStub(computer_page, {**_responses([], []), "list_practice_tasks": {"tasks": []}})

    computer_page.goto(f"{base_url}/#/progress")

    computer_page.wait_for_load_state("networkidle")
    assert stub.bodies("list_practice_tasks")
    expect(computer_page.get_by_test_id("practice-metrics")).to_have_count(0)


def test_long_series_scrolls_sideways_on_a_phone(phone_page: Page, base_url: str) -> None:
    values = [float(60 + index) for index in range(MANY_POINTS)]
    ApiStub(phone_page, _responses(values, values))

    phone_page.goto(f"{base_url}/#/progress")

    scroller = phone_page.get_by_test_id(f"metric-chart-{TASK_ID}-speed").locator("xpath=..")
    expect(scroller).to_be_visible()
    assert scroller.evaluate("node => node.scrollWidth > node.clientWidth")
    assert phone_page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")


def test_practice_list_starts_a_task(computer_page: Page, base_url: str) -> None:
    started = {"session_id": "s-1", "item": {"item_id": TASK_ID, "type": "practice-task@1", "body": {}, "view_url": FRAME_URL, "media": [], "context": "practice", "unit_id": "u1", "self_rated": False}}
    stub = ApiStub(computer_page, {"list_practice_tasks": {"tasks": [_task()]}, "start_practice": started})

    computer_page.goto(f"{base_url}/#/practice")

    card = computer_page.get_by_test_id(f"practice-task-{TASK_ID}")
    expect(card).to_contain_text("Lea en voz alta.")
    expect(card).to_contain_text("Velocidad: target 120 wpm (higher is better)")
    expect(card).to_contain_text("Errores: target 2 count (lower is better)")
    expect(card).to_contain_text("Last session: 2026-12-21")
    card.get_by_role("button", name="Start").click()
    expect(card).to_have_count(0)
    assert stub.bodies("list_practice_tasks") == [{"subject_id": "s1", "path_id": "p1"}]
    assert stub.bodies("start_practice") == [{"subject_id": "s1", "path_id": "p1", "item_id": TASK_ID, "device": "computer"}]
