import json
from collections.abc import Iterator
from contextlib import contextmanager
from urllib.parse import quote

import pytest
from playwright.sync_api import Frame, Page, expect

from organon.kit.harness_server import HarnessMode, HarnessServer
from organon.kit.manifest import load_manifest
from organon.plugins.files import BUILTIN_PLUGINS_DIR

BACK = "En un lugar de la Mancha"


@contextmanager
def _open(page: Page, plugin_id: str, fixture: str, mode: HarnessMode, query: str = "") -> Iterator[Frame]:
    manifest = load_manifest(BUILTIN_PLUGINS_DIR / plugin_id)
    with HarnessServer(manifest) as server:
        page.goto(server.page_url(f"fixtures/bodies/{fixture}", mode) + query)
        expect(page.get_by_test_id("harness-status")).to_have_text("ready")
        yield next(frame for frame in page.frames if frame != page.main_frame)


def test_flashcard_hides_back_until_reveal(phone_page: Page) -> None:
    query = "&answer=" + quote(json.dumps({"back": BACK}))
    with _open(phone_page, "flashcard", "spanish.json", HarnessMode.FRAME, query) as frame:
        expect(frame.get_by_test_id("front")).not_to_be_empty()
        expect(frame.get_by_test_id("back")).to_be_hidden()
        expect(frame.get_by_test_id("rate-3")).to_have_count(0)
        frame.get_by_test_id("show-answer").tap()
        expect(frame.get_by_test_id("back")).to_have_text(BACK)
        frame.get_by_test_id("rate-3").tap()
        expect(phone_page.get_by_test_id("harness-output")).to_contain_text('"rating": 3')


def test_choice_submit_sends_selected(phone_page: Page) -> None:
    with _open(phone_page, "choice", "single.json", HarnessMode.FRAME) as frame:
        frame.get_by_test_id("option-2").tap()
        frame.get_by_test_id("submit").tap()
        output = phone_page.get_by_test_id("harness-output")
        expect(output).to_contain_text('"selected"')
        assert json.loads(output.inner_text()) == {"selected": [2]}


def test_feedback_shown_in_place(phone_page: Page) -> None:
    with _open(phone_page, "typed-answer", "mancha.json", HarnessMode.FEEDBACK) as frame:
        frame.get_by_test_id("answer-input").fill("mancha")
        frame.get_by_test_id("submit").tap()
        expect(phone_page.get_by_test_id("harness-status")).to_have_text("feedback-shown")
        assert json.loads(phone_page.get_by_test_id("harness-output").inner_text()) == {"text": "mancha"}
        for test_id in ("feedback", "correct-answer", "source-link"):
            expect(frame.get_by_test_id(test_id)).to_be_visible()


@pytest.mark.parametrize("rating", [1, 2, 3, 4])
def test_flashcard_rating_buttons_stay_visible_on_phone(phone_page: Page, rating: int) -> None:
    query = "&answer=" + quote(json.dumps({"back": BACK}))
    with _open(phone_page, "flashcard", "spanish.json", HarnessMode.FRAME, query) as frame:
        frame.get_by_test_id("show-answer").tap()
        frame.get_by_test_id(f"rate-{rating}").tap()
        expect(phone_page.get_by_test_id("harness-output")).to_contain_text(f'"rating": {rating}')
        for button in range(1, 5):
            expect(frame.get_by_test_id(f"rate-{button}")).to_be_in_viewport(ratio=0.99)
