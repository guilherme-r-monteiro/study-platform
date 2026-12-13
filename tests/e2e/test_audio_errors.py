from pathlib import Path

from playwright.sync_api import Page, expect

from tests.e2e.study_seed import Study, corpus_url, study_items, wait_ready  # noqa: F401
from tests.integration.item_seeds import PATH_ID

EXAMPLES = Path(__file__).resolve().parents[2] / "plugin-kit" / "examples"
GRADER = "fixture-audio-grader"
ITEM_TYPE = "read-aloud"
GAP_RECORDING = EXAMPLES / GRADER / "fixtures" / "recording-gap.wav"
BODY = {"prompt": "Read the first sentence aloud.", "text": "En un lugar de la Mancha, de cuyo nombre no quiero acordarme"}
START_TOLERANCE_S = 0.1
MARKER = "[data-testid=audio-timeline] [data-testid=audio-error]"
TIMELINE_AUDIO = "[data-testid=audio-timeline] audio"
CURRENT_TIME_SCRIPT = "(audio) => audio.currentTime"


def _install(study: Study, plugin_id: str, headers: dict[str, str]) -> None:
    response = study.client.post("/api/v1/install_plugin", json={"source_path": str(EXAMPLES / plugin_id)})
    assert response.status_code == 200, response.text
    if response.json()["state"] == "awaiting_confirmation":
        confirm = {"plugin_id": plugin_id, "version": "1.0.0", "decision": "confirm"}
        assert study.client.post("/api/v1/confirm_plugin", json=confirm, headers=headers).status_code == 200


def _enable(study: Study, plugin_id: str) -> None:
    seeded = study.seeded
    study.call("enable_plugin", {"subject_id": seeded.subject_id, "path_id": PATH_ID, "plugin_id": plugin_id, "major": 1})


def _read_aloud_item(study: Study) -> str:
    seeded = study.seeded
    headers = {"Origin": study.url}
    _install(study, GRADER, headers)
    _enable(study, GRADER)
    _install(study, ITEM_TYPE, headers)
    _enable(study, ITEM_TYPE)
    item = {
        "type": f"{ITEM_TYPE}@1",
        "unit_id": seeded.leaves[0],
        "body": BODY,
        "answer": {},
        "citations": [{"passage_id": seeded.passages[0], "quote": "En un lugar de la Mancha"}],
    }
    return study.call("add_items", {"subject_id": seeded.subject_id, "path_id": PATH_ID, "items": [item]})["item_ids"][0]


def _submit_recording(page: Page, study: Study) -> None:
    item_id = _read_aloud_item(study)
    page.goto(f"{study.url}/#/item/{item_id}")
    wait_ready(page)
    page.get_by_test_id("file-audio").set_input_files(GAP_RECORDING)
    expect(page.get_by_test_id("uploaded-file")).to_be_visible()
    page.get_by_test_id("item-submit").click()
    expect(page.locator(MARKER)).to_have_count(1)


def test_marker_seeks_audio(computer_page: Page, study_items: Study) -> None:  # noqa: F811
    _submit_recording(computer_page, study_items)
    marker = computer_page.locator(MARKER)
    start = float(marker.get_attribute("data-start"))
    marker.click()
    current = computer_page.locator(TIMELINE_AUDIO).evaluate(CURRENT_TIME_SCRIPT)
    assert abs(current - start) <= START_TOLERANCE_S


def test_marker_fits_a_phone_screen(phone_page: Page, study_items: Study) -> None:  # noqa: F811
    _submit_recording(phone_page, study_items)
    box = phone_page.locator(MARKER).bounding_box()
    viewport = phone_page.viewport_size
    assert box["x"] >= 0 and box["x"] + box["width"] <= viewport["width"]
    assert box["width"] >= 44 and box["height"] >= 44
