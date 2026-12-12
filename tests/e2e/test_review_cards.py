from playwright.sync_api import Page, expect

from tests.e2e.study_seed import Study, corpus_url, current_view, rate_current, study_items  # noqa: F401
from tests.integration.item_seeds import PATH_ID
from tests.integration.session_seeds import SESSION_NOW

TYPED_ANSWER_INDEX = 3
CARD_COUNT = 4


def _four_cards_and_one_choice(study: Study) -> None:  # noqa: F811
    seeded = study.seeded
    subject = {"subject_id": seeded.subject_id}
    study.call("retire_item", {**subject, "item_id": seeded.item_ids[TYPED_ANSWER_INDEX], "reason": "not in this test"})
    card = {
        "type": "flashcard@1",
        "unit_id": seeded.leaves[0],
        "body": {"front": "¿Quién vivía en la Mancha?"},
        "answer": {"back": "Un hidalgo"},
        "citations": [{"passage_id": seeded.passages[0], "quote": "En un lugar de la Mancha"}],
    }
    study.call("add_items", {**subject, "path_id": PATH_ID, "items": [card]})
    study.call("_test/clock", {"now": SESSION_NOW})
    study.call("_test/prebuild", {**subject, "path_id": PATH_ID})


def test_only_self_rated_items(phone_page: Page, study_items: Study) -> None:  # noqa: F811
    _four_cards_and_one_choice(study_items)
    phone_page.goto(f"{study_items.url}/#/review")

    expect(phone_page.get_by_test_id("session-progress")).to_have_text(f"1 of {CARD_COUNT}")
    shown = []
    for position in range(1, CARD_COUNT + 1):
        expect(phone_page.get_by_test_id("session-progress")).to_have_text(f"{position} of {CARD_COUNT}")
        shown.append(current_view(phone_page).get_attribute("data-item-id"))
        rate_current(phone_page, 3)
        phone_page.get_by_test_id("next").click()

    expect(phone_page.get_by_test_id("session-done")).to_have_text("Session done")
    assert len(set(shown)) == CARD_COUNT
    assert study_items.seeded.item_ids[2] not in shown
