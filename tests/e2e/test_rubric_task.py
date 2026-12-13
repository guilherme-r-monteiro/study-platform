from playwright.sync_api import Page, expect

from tests.e2e.rubric_seed import add_rubric_item
from tests.e2e.study_seed import Study, corpus_url, current_frame, study_items, wait_ready  # noqa: F401
from tests.integration.rubric_seeds import PNG

LEVEL_LAYOUT = "Some boxes overlap"
LEVEL_LABELS = "Each box has a label"
SELF_GRADE_TEXT = "67%"


def test_submit_needs_a_file_and_each_level(phone_page: Page, study_items: Study) -> None:  # noqa: F811
    item_id = add_rubric_item(study_items)
    phone_page.goto(f"{study_items.url}/#/item/{item_id}")
    wait_ready(phone_page)
    frame = current_frame(phone_page)
    submit = frame.get_by_test_id("submit")
    expect(submit).to_be_disabled()

    phone_page.get_by_test_id("file-photo").set_input_files(PNG)
    expect(phone_page.get_by_test_id("uploaded-file")).to_be_visible()
    expect(submit).to_be_disabled()
    frame.get_by_label(LEVEL_LAYOUT).check()
    expect(submit).to_be_disabled()
    frame.get_by_label(LEVEL_LABELS).check()
    expect(submit).to_be_enabled()


def test_self_grade_shows_with_reference_next_to_the_photo(computer_page: Page, study_items: Study) -> None:  # noqa: F811
    item_id = add_rubric_item(study_items)
    computer_page.goto(f"{study_items.url}/#/item/{item_id}")
    wait_ready(computer_page)
    frame = current_frame(computer_page)
    computer_page.get_by_test_id("file-photo").set_input_files(PNG)
    expect(computer_page.get_by_test_id("uploaded-file")).to_be_visible()
    frame.get_by_label(LEVEL_LAYOUT).check()
    frame.get_by_label(LEVEL_LABELS).check()
    frame.get_by_test_id("submit").click()

    expect(computer_page.get_by_test_id("grade-self")).to_contain_text(SELF_GRADE_TEXT)
    reference = computer_page.get_by_test_id("reference")
    media = computer_page.get_by_test_id("input-media")
    expect(reference).to_contain_text("la Mancha")
    expect(media.locator("img")).to_be_visible()
    first, second = reference.bounding_box(), media.bounding_box()
    assert abs(first["y"] - second["y"]) < 4 and first["x"] < second["x"]
    expect(computer_page.get_by_test_id("next")).to_be_visible()


def test_reference_stacks_above_the_photo_on_a_phone(phone_page: Page, study_items: Study) -> None:  # noqa: F811
    item_id = add_rubric_item(study_items)
    phone_page.goto(f"{study_items.url}/#/item/{item_id}")
    wait_ready(phone_page)
    frame = current_frame(phone_page)
    phone_page.get_by_test_id("file-photo").set_input_files(PNG)
    expect(phone_page.get_by_test_id("uploaded-file")).to_be_visible()
    frame.get_by_label(LEVEL_LAYOUT).check()
    frame.get_by_label(LEVEL_LABELS).check()
    frame.get_by_test_id("submit").click()

    reference = phone_page.get_by_test_id("reference").bounding_box()
    media = phone_page.get_by_test_id("input-media").bounding_box()
    assert media["y"] >= reference["y"] + reference["height"] - 1
