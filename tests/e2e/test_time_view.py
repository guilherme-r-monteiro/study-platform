from datetime import date, timedelta
from typing import Any

from playwright.sync_api import Page, expect

from tests.e2e.api_stub import ApiStub

TARGET = 30
ACTUAL = 15.0
END_DAY = date(2026, 12, 14)


def _days(count: int) -> dict[str, Any]:
    return {
        "days": [
            {"day": (END_DAY - timedelta(days=offset)).isoformat(), "target_minutes": TARGET, "actual_minutes": ACTUAL}
            for offset in reversed(range(count))
        ]
    }


def _span(body: dict[str, Any]) -> int:
    return (date.fromisoformat(body["to"]) - date.fromisoformat(body["from"])).days + 1


def test_period_select_changes_request(computer_page: Page, base_url: str) -> None:
    stub = ApiStub(computer_page, {"get_time_details": _days(14)})

    computer_page.goto(f"{base_url}/#/plan/time?to={END_DAY.isoformat()}")

    expect(computer_page.get_by_test_id("time-row")).to_have_count(14)
    expect(computer_page.get_by_test_id("time-mean")).to_contain_text("30.0")
    expect(computer_page.get_by_test_id("time-mean")).to_contain_text("15.0")
    assert [_span(body) for body in stub.bodies("get_time_details")] == [14]
    assert stub.bodies("get_time_details")[0]["to"] == END_DAY.isoformat()

    with computer_page.expect_response(lambda response: response.url.endswith("/get_time_details")):
        computer_page.get_by_test_id("time-period").select_option("30")

    assert len(stub.bodies("get_time_details")) > 1
    assert _span(stub.bodies("get_time_details")[-1]) == 30
