from playwright.sync_api import Page, expect

from tests.e2e.study_seed import Study, corpus_url, study  # noqa: F401

TEXTS = {"summary": "Un hidalgo vive en la Mancha.", "debate": "Prefiero pedir tapas en la Mancha."}


def test_summary_and_debate_saved(phone_page: Page, study: Study) -> None:  # noqa: F811
    unit_id = study.seeded.leaves[0]
    for kind, text in TEXTS.items():
        phone_page.goto(f"{study.url}/#/write/{unit_id}")
        phone_page.get_by_test_id("write-kind").select_option(kind)
        phone_page.get_by_test_id("write-text").fill(text)
        phone_page.get_by_test_id("write-save").click()

        expect(phone_page.get_by_test_id("write-saved")).to_contain_text("Saved on")
        expect(phone_page.get_by_test_id("write-saved").get_by_role("link")).to_have_attribute(
            "href", f"#/history/unit/{unit_id}"
        )
    history = study.call("get_input_history", {"subject_id": study.seeded.subject_id, "unit_id": unit_id})
    assert sorted(entry["kind"] for entry in history["inputs"]) == ["debate", "summary"]
    assert phone_page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
