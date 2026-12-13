import sqlite3
from pathlib import Path

from playwright.sync_api import Page, expect

from tests.e2e.study_seed import Study, corpus_url, current_frame, study_items, wait_ready  # noqa: F401
from tests.integration.item_seeds import PATH_ID

CHOICE_INDEX = 2
RIGHT_OPTION = "No hace mucho tiempo"


def test_test_context_grades_and_stores(phone_page: Page, study_items: Study, tmp_path: Path) -> None:  # noqa: F811
    seeded = study_items.seeded
    item_id = seeded.item_ids[CHOICE_INDEX]

    phone_page.goto(f"{study_items.url}/#/item/{item_id}?context=test")
    wait_ready(phone_page)
    expect(phone_page.get_by_test_id("item-prompt")).to_contain_text("¿Cuándo vivía el hidalgo?")
    frame = current_frame(phone_page)
    frame.get_by_role("radio", name=RIGHT_OPTION, exact=True).click()
    frame.get_by_role("button", name="Check").click()
    phone_page.get_by_test_id("confidence-sure").click()
    phone_page.get_by_test_id("item-submit").click()

    expect(phone_page.get_by_test_id("feedback")).to_be_visible()
    expect(phone_page.get_by_test_id("grade-score")).to_have_text("100%")
    expect(phone_page.get_by_test_id("correct-answer")).to_contain_text(RIGHT_OPTION)
    expect(phone_page.get_by_test_id("source-link")).to_have_attribute("href", f"#/source/{item_id}")
    expect(phone_page.get_by_test_id("next")).to_have_count(0)
    database = tmp_path / "home" / "subjects" / seeded.subject_id / "subject.sqlite"
    with sqlite3.connect(database) as conn:
        stored = conn.execute("SELECT count(*) FROM input WHERE item_id = ? AND context = 'test'", (item_id,)).fetchone()
    assert stored == (1,)


def test_prompt_markdown_and_math_on_host(computer_page: Page, study_items: Study) -> None:  # noqa: F811
    seeded = study_items.seeded
    item = {
        "type": "numeric@1",
        "unit_id": seeded.leaves[0],
        "body": {"prompt": "Compute **twice** $x^2$ for $x = 3$", "unit": "m"},
        "answer": {"value": 18, "unit": "m"},
        "citations": [{"passage_id": seeded.passages[0], "quote": "En un lugar de la Mancha"}],
    }
    item_id = study_items.call("add_items", {"subject_id": seeded.subject_id, "path_id": PATH_ID, "items": [item]})["item_ids"][0]

    computer_page.goto(f"{study_items.url}/#/item/{item_id}")
    wait_ready(computer_page)

    prompt = computer_page.get_by_test_id("item-prompt")
    expect(prompt.locator("strong")).to_have_text("twice")
    expect(prompt.locator(".katex").first).to_be_visible()
