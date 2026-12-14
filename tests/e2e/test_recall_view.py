from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from playwright.sync_api import Browser, BrowserContext, Page, Playwright, Route, expect

from tests.e2e.study_seed import Study, corpus_url, study  # noqa: F401

WAV = Path(__file__).resolve().parents[1] / "fixtures" / "corpus" / "es-recall-6s.wav"
TRANSCRIPT = "hola mundo"
PENDING_POLLS = 2
TRANSCRIPT_TIMEOUT_MS = 20_000
RECORD_MS = 1500
FAKE_MIC_ARGS = [
    "--use-fake-device-for-media-stream",
    "--use-fake-ui-for-media-stream",
    f"--use-file-for-fake-audio-capture={WAV}",
]


@pytest.fixture
def fake_mic_page(playwright_instance: Playwright) -> Iterator[Page]:
    browser: Browser = playwright_instance.chromium.launch(args=FAKE_MIC_ARGS)
    context: BrowserContext = browser.new_context(permissions=["microphone"])
    yield context.new_page()
    context.close()
    browser.close()


def _stub_recall(page: Page, pending_polls: int) -> None:
    seen: list[int] = []

    def handle(route: Route) -> None:
        response = route.fetch()
        body: dict[str, Any] = response.json()
        seen.append(1)
        done = len(seen) > pending_polls
        body = body | ({"transcript_state": "done", "transcript": TRANSCRIPT} if done else {"transcript_state": "running", "transcript": None})
        route.fulfill(response=response, json=body)

    page.route("**/api/v1/get_recall", handle)


def _record_and_stop(page: Page, study: Study) -> None:  # noqa: F811
    page.goto(f"{study.url}/#/recall/{study.seeded.leaves[0]}")
    page.get_by_test_id("recall-speak").click()
    expect(page.get_by_test_id("recall-idea").first).to_be_visible()
    page.get_by_test_id("recall-record").click()
    expect(page.get_by_test_id("recall-status")).to_have_text("Recording")
    page.wait_for_timeout(RECORD_MS)
    page.get_by_test_id("recall-stop").click()


def test_spoken_recall_uploads_and_shows_transcript(fake_mic_page: Page, study: Study) -> None:  # noqa: F811
    _stub_recall(fake_mic_page, pending_polls=0)

    _record_and_stop(fake_mic_page, study)

    expect(fake_mic_page.get_by_test_id("recall-transcript")).to_have_text(TRANSCRIPT, timeout=TRANSCRIPT_TIMEOUT_MS)
    fake_mic_page.get_by_test_id("recall-finish").click()
    expect(fake_mic_page.get_by_test_id("recall-result")).to_contain_text("Next recall")


def test_marks_before_transcript_are_kept(fake_mic_page: Page, study: Study) -> None:  # noqa: F811
    _stub_recall(fake_mic_page, pending_polls=PENDING_POLLS)

    _record_and_stop(fake_mic_page, study)
    expect(fake_mic_page.get_by_test_id("recall-transcript")).to_be_hidden()
    first = fake_mic_page.get_by_test_id("recall-idea").first.locator("input")
    first.check()
    expect(fake_mic_page.get_by_test_id("recall-transcript")).to_be_visible(timeout=TRANSCRIPT_TIMEOUT_MS)

    expect(first).to_be_checked()


def test_microphone_refusal_keeps_write_mode(computer_page: Page, study: Study) -> None:  # noqa: F811
    computer_page.goto(f"{study.url}/#/recall/{study.seeded.leaves[0]}")
    computer_page.get_by_test_id("recall-speak").click()
    computer_page.get_by_test_id("recall-record").click()

    expect(computer_page.get_by_test_id("recall-status")).to_have_text("Microphone not allowed")

    computer_page.get_by_test_id("recall-write").click()
    computer_page.get_by_test_id("recall-text").fill("No recuerdo nada.")
    computer_page.get_by_test_id("recall-finish").click()
    expect(computer_page.get_by_test_id("recall-result")).to_contain_text("Score: 0%")
