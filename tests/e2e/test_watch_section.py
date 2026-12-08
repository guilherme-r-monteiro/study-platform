from collections.abc import Iterator
from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

from tests.e2e.test_corpus_section import _call, _new_subject, corpus_url
from tests.media_seed import END_S, START_S, seed_audio_leaf

STUB_MEDIA = """
const stub = (name, descriptor) => Object.defineProperty(HTMLMediaElement.prototype, name, descriptor);
stub("currentTime", { get() { return this.stubTime ?? 0; }, set(value) { this.stubTime = value; } });
stub("error", { get: () => null });
"""
MEDIA = "[data-testid=watch-media]"
CURRENT_TIME = "(media) => media.currentTime"
PLAYBACK_RATE = f"document.querySelector('{MEDIA}')?.playbackRate === 1.5"


@pytest.fixture
def watch_url(corpus_url: str, tmp_path: Path) -> Iterator[str]:
    subject_id = _new_subject(corpus_url)
    unit_id = seed_audio_leaf(tmp_path / "home", subject_id)
    yield f"{corpus_url}/#/watch/{unit_id}"


def test_span_attributes_and_fragment(computer_page: Page, watch_url: str) -> None:
    computer_page.goto(watch_url)

    media = computer_page.locator(MEDIA)
    expect(media).to_have_attribute("data-start", str(START_S))
    expect(media).to_have_attribute("data-end", str(END_S))
    assert media.get_attribute("src").endswith(f"#t={START_S},{END_S}")
    expect(computer_page.locator("[data-testid=watch-time]")).to_have_text("0:00 / 0:30")


def test_speed_choice_is_kept(computer_page: Page, watch_url: str) -> None:
    computer_page.goto(watch_url)
    computer_page.select_option("[data-testid=watch-speed]", "1.5")
    computer_page.wait_for_function(PLAYBACK_RATE)

    computer_page.reload()

    expect(computer_page.locator("[data-testid=watch-speed]")).to_have_value("1.5")
    computer_page.wait_for_function(PLAYBACK_RATE)


def test_controls_stay_in_span(computer_page: Page, watch_url: str, corpus_url: str) -> None:
    computer_page.add_init_script(STUB_MEDIA)
    computer_page.goto(watch_url)
    media = computer_page.locator(MEDIA)

    computer_page.click("[data-testid=watch-back]")
    assert media.evaluate(CURRENT_TIME) == START_S

    media.evaluate(f"(media) => (media.currentTime = {END_S})")
    computer_page.click("[data-testid=watch-forward]")
    assert media.evaluate(CURRENT_TIME) == END_S
