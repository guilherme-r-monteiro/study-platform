from playwright.sync_api import Page, expect

from tests.e2e.study_seed import Study, corpus_url, study_items  # noqa: F401

LINE_LABEL = r"^lines? \d+(–\d+)?$"


def test_passages_and_locators(phone_page: Page, study_items: Study) -> None:  # noqa: F811
    seeded = study_items.seeded
    unit_id = seeded.leaves[0]
    unit = study_items.call("get_unit", {"subject_id": seeded.subject_id, "unit_id": unit_id, "format": "passages"})

    phone_page.goto(f"{study_items.url}/#/read/{unit_id}")

    expect(phone_page.get_by_test_id("read-title")).to_have_text(unit["title"])
    passages = phone_page.get_by_test_id("passage")
    expect(passages).to_have_count(len(unit["passages"]))
    expect(phone_page.get_by_test_id("passage-locator")).to_have_count(len(unit["passages"]))
    expect(passages.first).to_have_attribute("data-passage-id", unit["passages"][0]["passage_id"])
    expect(passages.first).to_contain_text("En un lugar de la Mancha")
    for label in phone_page.get_by_test_id("passage-locator").all_text_contents():
        assert label.startswith("line"), label
    expect(phone_page.get_by_test_id("read-origin")).to_contain_text("es-quijote.md")
    expect(phone_page.get_by_test_id("open-source")).to_have_count(0)
    assert phone_page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")


def test_locator_labels(computer_page: Page, study_items: Study) -> None:  # noqa: F811
    computer_page.goto(f"{study_items.url}/#/read/{study_items.seeded.leaves[0]}")
    expect(computer_page.get_by_test_id("read-title")).to_be_visible()
    labels = computer_page.evaluate(
        """import('/js/sections/read.js').then(({ locatorLabel }) => [
          locatorLabel({ page: 12, page_label: '12', char_start: 0, char_end: 5 }, 1),
          locatorLabel({ page: 12, page_label: '12', page_end: 13 }, 1),
          locatorLabel({ line_start: 10, line_end: 14 }, 1),
          locatorLabel({ start_s: 80, end_s: 125 }, 1),
        ])"""
    )
    assert labels == ["p. 12", "p. 12–13", "lines 10–14", "01:20–02:05"]
