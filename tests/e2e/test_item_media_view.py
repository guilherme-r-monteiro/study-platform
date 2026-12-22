import re
from pathlib import Path
from typing import Any

from playwright.sync_api import Page, expect

from tests.e2e.study_seed import Study, corpus_url, study_items, wait_ready  # noqa: F401
from tests.integration.item_seeds import PATH_ID
from tests.integration.session_seeds import QUOTE_PLACE
from tests.media_seed import seed_file_source

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
DRAWING = FIXTURES / "corpus" / "drawing.png"
BOX = FIXTURES / "media" / "box.glb"
SOUND = FIXTURES / "corpus" / "es-recall-6s.wav"
END_S = 4
TOLERANCE_S = 0.3
PHONE_WIDTH = 360
PLAY_AND_WAIT = """async (audio) => {
  const events = [];
  const started = performance.now();
  ["loadedmetadata", "play", "playing", "pause", "seeking", "seeked", "timeupdate", "waiting", "ended"].forEach((name) =>
    audio.addEventListener(name, () => events.push(`${Math.round(performance.now() - started)} ${name} ${audio.currentTime.toFixed(3)}`)));
  audio.muted = true;
  events.push(`start ready=${audio.readyState} time=${audio.currentTime}`);
  await audio.play();
  await new Promise((resolve) => setTimeout(resolve, 3000));
  return { paused: audio.paused, time: audio.currentTime, events };
}"""
PAGE_WIDTH = "document.documentElement.scrollWidth"
IS_ZOOMED = re.compile("is-zoomed")


def _media_item(study_items: Study, tmp_path: Path) -> str:
    seeded = study_items.seeded
    home = tmp_path / "home"
    image = seed_file_source(home, seeded.subject_id, "src-drawing", DRAWING, "text")
    model = seed_file_source(home, seeded.subject_id, "src-box", BOX, "text")
    seed_file_source(home, seeded.subject_id, "src-sound", SOUND, "audio")
    item = {
        "type": "flashcard@1",
        "unit_id": seeded.leaves[0],
        "body": {"front": "Mire y escuche"},
        "answer": {"back": QUOTE_PLACE},
        "media": [
            {"kind": "image_region", "source_id": "src-drawing", "file": image, "region": [0.0, 0.0, 0.4, 1.0],
             "alt": "Primera caja"},
            {"kind": "audio_range", "source_id": "src-sound", "start_s": 2, "end_s": END_S},
            {"kind": "model3d", "source_id": "src-box", "file": model, "alt": "Un cubo"},
        ],
        "citations": [{"passage_id": seeded.passages[0], "quote": QUOTE_PLACE}],
    }
    added = study_items.call("add_items", {"subject_id": seeded.subject_id, "path_id": PATH_ID, "items": [item]})
    return added["item_ids"][0]


def _open(page: Page, study_items: Study, tmp_path: Path) -> None:
    item_id = _media_item(study_items, tmp_path)
    page.goto(f"{study_items.url}/#/item/{item_id}")
    wait_ready(page)


def test_audio_range_stops_at_end(computer_page: Page, study_items: Study, tmp_path: Path) -> None:  # noqa: F811
    _open(computer_page, study_items, tmp_path)
    audio = computer_page.get_by_test_id("media-audio_range-1").locator("audio")
    result: dict[str, Any] = audio.evaluate(PLAY_AND_WAIT)
    assert result["paused"] is True, result["events"]
    assert abs(result["time"] - END_S) < TOLERANCE_S, result["events"]


def test_replay_starts_again_at_the_start(computer_page: Page, study_items: Study, tmp_path: Path) -> None:  # noqa: F811
    _open(computer_page, study_items, tmp_path)
    audio = computer_page.get_by_test_id("media-audio_range-1").locator("audio")
    audio.evaluate(PLAY_AND_WAIT)
    audio.evaluate("(audio) => { audio.muted = true; }")
    computer_page.get_by_test_id("media-replay-1").click()
    computer_page.wait_for_function("document.querySelector('[data-testid=media-audio_range-1] audio').currentTime < 3.5")
    assert audio.evaluate("(audio) => audio.currentTime") >= 2 - TOLERANCE_S


def test_media_show_on_the_phone_and_fit_the_page(phone_page: Page, study_items: Study, tmp_path: Path) -> None:  # noqa: F811
    _open(phone_page, study_items, tmp_path)
    expect(phone_page.get_by_test_id("media-image_region-0").locator("img")).to_have_attribute("alt", "Primera caja")
    expect(phone_page.get_by_test_id("media-image_region-0")).to_be_visible()
    expect(phone_page.get_by_test_id("media-audio_range-1")).to_be_visible()
    expect(phone_page.get_by_test_id("media-model3d-2")).to_be_visible()
    phone_page.wait_for_function("customElements.get('model-viewer') !== undefined")
    assert phone_page.evaluate(PAGE_WIDTH) <= PHONE_WIDTH
    model = phone_page.get_by_test_id("media-model3d-2").locator("model-viewer")
    expect(model).to_have_attribute("alt", "Un cubo")
    expect(model).to_have_attribute("touch-action", "pan-y")


def test_zoom_shows_only_the_region(computer_page: Page, study_items: Study, tmp_path: Path) -> None:  # noqa: F811
    _open(computer_page, study_items, tmp_path)
    figure = computer_page.get_by_test_id("media-image_region-0")
    expect(figure.locator(".media-outline")).to_be_visible()
    computer_page.get_by_test_id("media-zoom-0").click()
    expect(figure).to_have_class(IS_ZOOMED)
    expect(figure.locator(".media-outline")).to_be_hidden()
    computer_page.get_by_test_id("media-zoom-0").click()
    expect(figure.locator(".media-outline")).to_be_visible()
