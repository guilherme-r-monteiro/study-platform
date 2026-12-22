from pathlib import Path

from playwright.sync_api import Page, expect

from organon.speech.cache import speech_path
from organon.store.db import subject_dir

from tests.e2e.study_seed import Study, corpus_url, study_items  # noqa: F401

ITEM_TEXT = "En un lugar de la **Mancha**, de cuyo nombre no quiero acordarme."
UNIT_TEXT = "Capítulo dos. El hidalgo sale de su casa."
AUDIO = "[data-testid=listen-audio]"


def _seed_narrations(study: Study) -> tuple[str, str]:
    seeded = study.seeded
    item = study.call(
        "put_narration",
        {
            "subject_id": seeded.subject_id,
            "item_id": seeded.item_ids[0],
            "text": ITEM_TEXT,
        },
    )
    unit = study.call(
        "put_narration",
        {
            "subject_id": seeded.subject_id,
            "unit_id": seeded.leaves[1],
            "text": UNIT_TEXT,
        },
    )
    study.call("_test/run_jobs", {})
    return item["narration_id"], unit["narration_id"]


def _open_player(page: Page, study: Study, narration_id: str) -> None:
    page.goto(f"{study.url}/#/listen/{narration_id}")
    expect(page.get_by_test_id("listen-player")).to_be_visible()


def test_list_shows_each_narration_of_active_path(
    computer_page: Page,
    study_items: Study,  # noqa: F811
) -> None:  # noqa: F811
    _seed_narrations(study_items)
    computer_page.goto(f"{study_items.url}/#/listen")
    rows = computer_page.get_by_test_id("listen-row")
    expect(rows).to_have_count(2)
    expect(rows.first).to_contain_text("¿Dónde vivía el hidalgo?")


def test_speed_select_sets_playback_rate(
    computer_page: Page,
    study_items: Study,  # noqa: F811
) -> None:  # noqa: F811
    item_id, _ = _seed_narrations(study_items)
    _open_player(computer_page, study_items, item_id)
    computer_page.get_by_test_id("listen-speed").select_option("1.5")
    assert (
        computer_page.evaluate(f"document.querySelector('{AUDIO}').playbackRate") == 1.5
    )


def test_position_restores_after_reload(
    computer_page: Page,
    study_items: Study,  # noqa: F811
) -> None:  # noqa: F811
    item_id, _ = _seed_narrations(study_items)
    _open_player(computer_page, study_items, item_id)
    computer_page.evaluate(
        f"(() => {{ const a = document.querySelector('{AUDIO}'); a.currentTime = 2; a.dispatchEvent(new Event('pause')); }})()"
    )
    computer_page.reload()
    expect(computer_page.get_by_test_id("listen-player")).to_be_visible()
    position = computer_page.evaluate(f"document.querySelector('{AUDIO}').currentTime")
    assert abs(position - 2) < 0.5


def test_back15_never_goes_below_zero(computer_page: Page, study_items: Study) -> None:  # noqa: F811
    item_id, _ = _seed_narrations(study_items)
    _open_player(computer_page, study_items, item_id)
    computer_page.evaluate(f"document.querySelector('{AUDIO}').currentTime = 5")
    computer_page.get_by_test_id("listen-back15").click()
    assert computer_page.evaluate(f"document.querySelector('{AUDIO}').currentTime") == 0


def test_source_link_targets(computer_page: Page, study_items: Study) -> None:  # noqa: F811
    seeded = study_items.seeded
    item_id, unit_id = _seed_narrations(study_items)
    _open_player(computer_page, study_items, item_id)
    expect(computer_page.get_by_test_id("listen-source")).to_have_attribute(
        "href", f"#/source/{seeded.item_ids[0]}"
    )
    _open_player(computer_page, study_items, unit_id)
    expect(computer_page.get_by_test_id("listen-source")).to_have_attribute(
        "href", f"#/read/{seeded.leaves[1]}"
    )


def test_not_ready_without_file(computer_page: Page, study_items: Study, tmp_path: Path) -> None:  # noqa: F811
    item_id, _ = _seed_narrations(study_items)
    subject_id = study_items.seeded.subject_id
    key = study_items.call("get_narration", {"subject_id": subject_id, "narration_id": item_id})["speech_key"]
    speech_path(subject_dir(tmp_path / "home", subject_id), key).unlink()
    computer_page.goto(f"{study_items.url}/#/listen/{item_id}")
    expect(computer_page.get_by_test_id("listen-not-ready")).to_be_visible()
    expect(computer_page.get_by_test_id("listen-play")).to_have_count(0)
