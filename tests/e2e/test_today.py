from playwright.sync_api import Page, expect

from tests.e2e.study_seed import Study, corpus_url, current_frame, current_view, rate_current, study, wait_ready  # noqa: F401
from tests.integration.session_seeds import QUOTE_PLACE

WRONG_OPTION = "Hace mucho tiempo"
RIGHT_OPTION = "No hace mucho tiempo"


def _open_today(page: Page, study: Study) -> None:  # noqa: F811
    page.goto(f"{study.url}/#/today")
    wait_ready(page)


def test_answer_hidden_until_show_answer(phone_page: Page, study: Study) -> None:  # noqa: F811
    _open_today(phone_page, study)

    expect(phone_page.get_by_test_id("answer")).to_have_count(0)
    expect(phone_page.get_by_test_id("rate-3")).to_have_count(0)

    phone_page.get_by_test_id("show-answer").click()

    expect(phone_page.get_by_test_id("answer")).to_be_visible()
    expect(phone_page.get_by_test_id("answer")).to_contain_text(QUOTE_PLACE)
    expect(phone_page.get_by_test_id("rate-3")).to_be_visible()
    expect(phone_page.locator("[data-testid^=rate-]")).to_have_count(4)


def test_good_rating_shows_feedback_and_next(phone_page: Page, study: Study) -> None:  # noqa: F811
    _open_today(phone_page, study)
    expect(phone_page.get_by_test_id("session-progress")).to_have_text("1 of 5")

    rate_current(phone_page, 3)

    expect(phone_page.get_by_test_id("correct-answer")).to_contain_text(QUOTE_PLACE)
    expect(phone_page.get_by_test_id("source-link")).to_be_visible()
    expect(phone_page.get_by_test_id("source-link")).to_have_attribute("href", f"#/source/{study.seeded.item_ids[0]}")
    expect(phone_page.get_by_test_id("requeued")).to_have_count(0)

    phone_page.get_by_test_id("next").click()

    wait_ready(phone_page)
    expect(phone_page.get_by_test_id("session-progress")).to_have_text("2 of 5")
    expect(current_view(phone_page)).to_have_attribute("data-item-id", study.seeded.item_ids[1])
    expect(phone_page.get_by_test_id("feedback")).to_have_count(0)


def test_choice_wrong_shows_grader_feedback(computer_page: Page, study: Study) -> None:  # noqa: F811
    _open_today(computer_page, study)
    for _ in range(2):
        rate_current(computer_page, 3)
        computer_page.get_by_test_id("next").click()
    wait_ready(computer_page)
    expect(current_view(computer_page)).to_have_attribute("data-item-id", study.seeded.item_ids[2])

    frame = current_frame(computer_page)
    frame.get_by_role("radio", name=WRONG_OPTION, exact=True).click()
    frame.get_by_role("button", name="Check").click()

    expect(computer_page.get_by_test_id("grader-feedback")).to_be_visible()
    expect(computer_page.get_by_test_id("correct-answer")).to_contain_text(RIGHT_OPTION)
    expect(computer_page.get_by_test_id("grade-score")).to_have_text("0%")
    expect(computer_page.get_by_test_id("source-link")).to_be_visible()


def test_again_shows_requeue_note(phone_page: Page, study: Study) -> None:  # noqa: F811
    _open_today(phone_page, study)

    rate_current(phone_page, 1)

    expect(phone_page.get_by_test_id("requeued")).to_have_text("This item comes back later in this session.")
    phone_page.get_by_test_id("next").click()
    expect(phone_page.get_by_test_id("session-progress")).to_have_text("2 of 6")


def test_page_fits_phone_and_links_units(phone_page: Page, study: Study) -> None:  # noqa: F811
    _open_today(phone_page, study)

    expect(phone_page.get_by_test_id("read-unit")).to_have_count(2)
    expect(phone_page.get_by_test_id("read-unit").first).to_have_attribute("href", f"#/read/{study.seeded.leaves[0]}")
    phone_page.get_by_test_id("show-answer").click()
    expect(phone_page.get_by_test_id("rate-4")).to_be_visible()
    boxes = [phone_page.get_by_test_id(f"rate-{rating}").bounding_box() for rating in range(1, 5)]
    assert all(box["width"] >= 44 and box["height"] >= 44 for box in boxes)
    assert len({round(box["y"]) for box in boxes}) == 1
    assert len({round(box["width"]) for box in boxes}) == 1
    assert phone_page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
