from playwright.sync_api import Page, expect

from tests.e2e.rubric_seed import add_rubric_item, submit_through_api
from tests.e2e.study_seed import Study, corpus_url, study_items  # noqa: F401

COMMENT = "Clear boxes. Add the name of the house."
FIRST_AT = "2026-12-15T09:00:05-03:00"
SECOND_AT = "2026-12-15T09:10:05-03:00"


def _graded_history(study: Study) -> str:
    item_id = add_rubric_item(study)
    first = submit_through_api(study, item_id, {"layout": 1, "labels": 1}, FIRST_AT)
    submit_through_api(study, item_id, {"layout": 2, "labels": 1}, SECOND_AT)
    body = {"subject_id": study.seeded.subject_id, "input_id": first, "levels": {"layout": 2, "labels": 1}, "comment": COMMENT}
    study.call("put_agent_grade", body)
    return item_id


def test_self_and_agent_grade_side_by_side(computer_page: Page, study_items: Study) -> None:  # noqa: F811
    item_id = _graded_history(study_items)
    computer_page.goto(f"{study_items.url}/#/history/item/{item_id}")
    expect(computer_page.get_by_test_id("history-entry")).to_have_count(2)

    agent = computer_page.get_by_test_id("grade-agent")
    expect(agent).to_have_count(1)
    expect(agent).to_contain_text("Add the name of the house")
    entry = computer_page.get_by_test_id("history-entry").first
    self_grade = entry.get_by_test_id("grade-self")
    expect(self_grade).to_contain_text("67%")
    assert abs(agent.bounding_box()["y"] - self_grade.bounding_box()["y"]) < 4


def test_agent_grade_stacks_under_self_grade_on_a_phone(phone_page: Page, study_items: Study) -> None:  # noqa: F811
    item_id = _graded_history(study_items)
    phone_page.goto(f"{study_items.url}/#/history/item/{item_id}")
    agent = phone_page.get_by_test_id("grade-agent")
    expect(agent).to_be_visible()
    self_box = phone_page.get_by_test_id("history-entry").first.get_by_test_id("grade-self").bounding_box()
    assert agent.bounding_box()["y"] >= self_box["y"] + self_box["height"] - 1


def test_two_attempts_show_their_photos_side_by_side(computer_page: Page, study_items: Study) -> None:  # noqa: F811
    item_id = _graded_history(study_items)
    computer_page.goto(f"{study_items.url}/#/history/item/{item_id}")
    entries = computer_page.get_by_test_id("history-entry")
    entries.nth(0).locator("input[type=checkbox]").check()
    entries.nth(1).locator("input[type=checkbox]").check()

    compared = computer_page.get_by_test_id("history-side-by-side")
    expect(compared.get_by_test_id("input-media")).to_have_count(2)
    expect(compared.locator("img")).to_have_count(2)
