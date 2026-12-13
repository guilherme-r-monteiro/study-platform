from playwright.sync_api import Page, expect

from tests.e2e.study_seed import Study, corpus_url, study  # noqa: F401

WRITTEN_COUNT = 3
SIDE_BY_SIDE_MIN_WIDTH = 600


def _write_summaries(study: Study) -> None:  # noqa: F811
    for index in range(WRITTEN_COUNT):
        study.call(
            "submit_written",
            {
                "subject_id": study.seeded.subject_id,
                "unit_id": study.seeded.leaves[0],
                "kind": "summary",
                "text": f"Resumen {index}",
                "started_at": f"2026-12-07T08:0{index}:00-03:00",
                "seconds": 5,
            },
        )


def _open_history(page: Page, study: Study) -> None:  # noqa: F811
    _write_summaries(study)
    page.goto(f"{study.url}/#/history/unit/{study.seeded.leaves[0]}")
    expect(page.get_by_test_id("history-entry")).to_have_count(WRITTEN_COUNT)


def test_two_checked_entries_show_side_by_side(computer_page: Page, study: Study) -> None:  # noqa: F811
    _open_history(computer_page, study)

    computer_page.get_by_test_id("history-compare").nth(0).click()
    expect(computer_page.get_by_test_id("history-side-by-side")).to_have_count(0)
    computer_page.get_by_test_id("history-compare").nth(1).click()

    panes = computer_page.get_by_test_id("history-side-by-side").get_by_test_id("history-pane")
    expect(panes).to_have_count(2)
    first, second = (pane.bounding_box() for pane in panes.all())
    assert abs(first["y"] - second["y"]) < 1 and first["x"] < second["x"]
    expect(computer_page.get_by_test_id("history-entry").first).to_contain_text("Source")


def test_third_check_is_refused(phone_page: Page, study: Study) -> None:  # noqa: F811
    _open_history(phone_page, study)

    for index in range(2):
        phone_page.get_by_test_id("history-compare").nth(index).click()

    expect(phone_page.get_by_test_id("history-compare").nth(2).locator("input")).to_be_disabled()
    panes = phone_page.get_by_test_id("history-pane")
    first, second = (pane.bounding_box() for pane in panes.all())
    assert second["y"] > first["y"]
