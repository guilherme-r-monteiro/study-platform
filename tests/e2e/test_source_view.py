import hashlib

from playwright.sync_api import Page, expect

from tests.e2e.test_corpus_section import QUIJOTE, _call, corpus_url  # noqa: F401
from tests.e2e.test_paths_section import ACTIVE_PATH, seed_paths

QUOTE = "En un lugar de la Mancha"


def test_shows_unit_quote_and_origin(phone_page: Page, corpus_url: str) -> None:  # noqa: F811
    seed = seed_paths(corpus_url)
    leaf = seed.leaves[0]
    reference = {"subject_id": seed.subject_id, "unit_id": leaf["unit_id"], "format": "passages"}
    passage_id = _call(corpus_url, "get_unit", reference)["passages"][0]["passage_id"]
    item = {
        "type": "flashcard@1",
        "unit_id": leaf["unit_id"],
        "body": {"front": "A"},
        "answer": {"back": "B"},
        "citations": [{"passage_id": passage_id, "quote": QUOTE}],
    }
    body = {"subject_id": seed.subject_id, "path_id": ACTIVE_PATH, "items": [item]}
    item_id = _call(corpus_url, "add_items", body)["item_ids"][0]

    phone_page.goto(f"{corpus_url}/#/source/{item_id}")

    expect(phone_page.get_by_test_id("source-unit-title")).to_contain_text(leaf["title"])
    expect(phone_page.get_by_test_id("source-quote")).to_have_count(1)
    expect(phone_page.get_by_test_id("source-quote")).to_have_text(QUOTE)
    expect(phone_page.get_by_test_id("source-origin")).to_contain_text("Quijote")
    expect(phone_page.get_by_test_id("source-origin-path")).to_contain_text(QUIJOTE.name)
    expect(phone_page.get_by_test_id("source-entered")).to_be_visible()
    expect(phone_page.get_by_test_id("source-sha")).to_have_text(hashlib.sha256(QUIJOTE.read_bytes()).hexdigest()[:12])
    assert phone_page.get_by_test_id("source-back").bounding_box()["height"] >= 44
