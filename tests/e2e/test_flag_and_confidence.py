from playwright.sync_api import Page, expect

from tests.e2e.study_seed import Study, corpus_url, current_frame, study_items, wait_ready  # noqa: F401

CHOICE_INDEX = 2
RIGHT_OPTION = "No hace mucho tiempo"


def test_flag_needs_reason(phone_page: Page, study_items: Study) -> None:  # noqa: F811
    sent: list[str] = []
    phone_page.on("request", lambda request: sent.append(request.url) if request.url.endswith("/flag_item") else None)
    item_id = study_items.seeded.item_ids[CHOICE_INDEX]
    phone_page.goto(f"{study_items.url}/#/item/{item_id}")
    wait_ready(phone_page)

    phone_page.get_by_test_id("item-flag").click()
    phone_page.get_by_test_id("flag-send").click()

    expect(phone_page.get_by_role("dialog").get_by_text("Write a reason first.")).to_be_visible()
    assert sent == []
    expect(phone_page.get_by_test_id("flag-done")).to_have_count(0)

    phone_page.get_by_test_id("flag-reason").fill("La opción correcta está mal.")
    phone_page.get_by_test_id("flag-send").click()

    expect(phone_page.get_by_test_id("flag-done")).to_contain_text("Flagged")
    flags = study_items.call("list_flags", {"subject_id": study_items.seeded.subject_id, "path_id": "spanish-travel", "state": "open"})
    assert [flag["item_id"] for flag in flags["flags"]] == [item_id]


def test_submit_off_until_confidence(phone_page: Page, study_items: Study) -> None:  # noqa: F811
    item_id = study_items.seeded.item_ids[CHOICE_INDEX]
    phone_page.goto(f"{study_items.url}/#/item/{item_id}?context=test")
    wait_ready(phone_page)
    expect(phone_page.get_by_test_id("item-submit")).to_be_disabled()

    frame = current_frame(phone_page)
    frame.get_by_role("radio", name=RIGHT_OPTION, exact=True).click()
    frame.get_by_role("button", name="Check").click()
    expect(phone_page.get_by_test_id("item-submit")).to_be_disabled()

    phone_page.get_by_test_id("confidence-not-sure").click()
    expect(phone_page.get_by_test_id("item-submit")).to_be_enabled()
    phone_page.get_by_test_id("item-submit").click()

    expect(phone_page.get_by_test_id("grade-score")).to_have_text("100%")
    history = study_items.call("get_input_history", {"subject_id": study_items.seeded.subject_id, "item_id": item_id})
    assert [entry["confidence"] for entry in history["inputs"]] == ["not_sure"]
