import json
import sqlite3
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from organon.engine import grade_service
from organon.engine.grade.audio import AudioGraderFailed
from organon.kit import runner
from organon.kit.checks import frame
from organon.plugins.workers import close_pool
from organon.settings import Settings
from organon.store.db import database_path
from tests.integration.corpus_api import call
from tests.integration.item_seeds import PATH_ID
from tests.integration.rubric_seeds import open_session, submit, upload
from tests.integration.session_seeds import QUOTE_PLACE, Seeded, seed_path_items

EXAMPLES = Path(__file__).resolve().parents[2] / "plugin-kit" / "examples"
GRADER = "fixture-audio-grader"
ITEM_TYPE = "read-aloud"
GAP_RECORDING = EXAMPLES / GRADER / "fixtures" / "recording-gap.wav"
GAP_START_S, GAP_END_S, TIME_TOLERANCE_S = 2.0, 3.5, 0.2
GAP_SCORE, SCORE_TOLERANCE = 0.75, 0.02
BODY = {"prompt": "Read the first sentence aloud.", "text": "En un lugar de la Mancha, de cuyo nombre no quiero acordarme"}


@pytest.fixture(autouse=True)
def without_browser(monkeypatch: pytest.MonkeyPatch, test_settings: Settings):
    monkeypatch.setattr(runner, "GROUPS", tuple(group for group in runner.GROUPS if group.run is not frame.run))
    yield
    close_pool(test_settings.home)


@pytest.fixture
def origin(test_settings: Settings) -> dict[str, str]:
    return {"Origin": f"http://127.0.0.1:{test_settings.port}"}


def _path(seeded: Seeded) -> dict[str, str]:
    return {"subject_id": seeded.subject_id, "path_id": PATH_ID}


def _install(client: TestClient, plugin_id: str) -> dict[str, Any]:
    response = client.post("/api/v1/install_plugin", json={"source_path": str(EXAMPLES / plugin_id)})
    assert response.status_code == 200, response.text
    return response.json()


def _enable(client: TestClient, seeded: Seeded, plugin_id: str) -> Any:
    body = {**_path(seeded), "plugin_id": plugin_id, "major": 1}
    return client.post("/api/v1/enable_plugin", json=body)


def _confirmed_grader(client: TestClient, origin: dict[str, str]) -> None:
    assert _install(client, GRADER)["state"] == "awaiting_confirmation"
    confirm = {"plugin_id": GRADER, "version": "1.0.0", "decision": "confirm"}
    assert client.post("/api/v1/confirm_plugin", json=confirm, headers=origin).status_code == 200


def _read_aloud_item(client: TestClient, seeded: Seeded) -> str:
    assert _enable(client, seeded, ITEM_TYPE).status_code == 200
    item = {
        "type": f"{ITEM_TYPE}@1",
        "unit_id": seeded.leaves[0],
        "body": BODY,
        "answer": {},
        "citations": [{"passage_id": seeded.passages[0], "quote": QUOTE_PLACE}],
    }
    return call(client, "add_items", {**_path(seeded), "items": [item]})["item_ids"][0]


def _submitted(client: TestClient, origin: dict[str, str]) -> tuple[Seeded, str, dict[str, Any]]:
    seeded = seed_path_items(client)
    _confirmed_grader(client, origin)
    assert _enable(client, seeded, GRADER).status_code == 200
    assert _install(client, ITEM_TYPE)["state"] == "confirmed"
    item_id = _read_aloud_item(client, seeded)
    file_id = upload(client, seeded.subject_id, item_id, GAP_RECORDING, "audio/wav").json()["file_id"]
    session_id = open_session(client, seeded.subject_id, item_id)
    response = submit(client, seeded.subject_id, session_id, item_id, {"files": [file_id]})
    assert response.status_code == 200, response.text
    return seeded, item_id, response.json()


def test_gap_recording_error_times(client: TestClient, origin: dict[str, str]) -> None:
    _, _, result = _submitted(client, origin)
    grade = result["grade"]
    assert grade["grader"] == "plugin"
    assert abs(grade["score"] - GAP_SCORE) <= SCORE_TOLERANCE
    (error,) = grade["audio"]["errors"]
    assert error["label"] == "pause"
    assert abs(error["start_s"] - GAP_START_S) <= TIME_TOLERANCE_S
    assert abs(error["end_s"] - GAP_END_S) <= TIME_TOLERANCE_S


def test_errors_stored_with_input(client: TestClient, test_settings: Settings, origin: dict[str, str]) -> None:
    seeded, item_id, result = _submitted(client, origin)
    conn = sqlite3.connect(database_path(test_settings.home, seeded.subject_id))
    try:
        row = conn.execute(
            "SELECT g.grader, g.steps_json FROM grade g JOIN input i ON i.id = g.input_id WHERE i.id = ?",
            (result["input_id"],),
        ).fetchone()
    finally:
        conn.close()
    assert row[0] == "plugin"
    stored = json.loads(row[1])
    assert [error["label"] for error in stored["errors"]] == ["pause"]
    history = call(client, "get_input_history", {"subject_id": seeded.subject_id, "item_id": item_id})
    assert history["inputs"][0]["grades"][0]["steps"]["errors"] == stored["errors"]


def test_item_type_needs_enabled_grader(client: TestClient, origin: dict[str, str]) -> None:
    seeded = seed_path_items(client)
    _confirmed_grader(client, origin)
    assert _install(client, ITEM_TYPE)["state"] == "confirmed"
    refused = _enable(client, seeded, ITEM_TYPE)
    assert refused.status_code == 422
    assert (refused.json()["errors"][0]["code"], refused.json()["errors"][0]["field"]) == ("schema_violation", "audio_grader")
    assert _enable(client, seeded, GRADER).status_code == 200
    assert _enable(client, seeded, ITEM_TYPE).status_code == 200


def test_unconfirmed_grader_is_not_enabled(client: TestClient) -> None:
    seeded = seed_path_items(client)
    assert _install(client, GRADER)["server_parts"][0] == "worker/grader.py"
    refused = _enable(client, seeded, GRADER)
    assert (refused.status_code, refused.json()["errors"][0]["code"]) == (409, "plugin_not_confirmed")


@pytest.mark.parametrize(
    ("code", "message"),
    [("worker_timeout", "The grader took too long"), ("plugin_result_invalid", "The grader failed")],
)
def test_failed_grader_stores_input_without_grade(
    client: TestClient, test_settings: Settings, origin: dict[str, str], monkeypatch: pytest.MonkeyPatch, code: str, message: str
) -> None:
    def failing(*_: Any) -> None:
        raise AudioGraderFailed(code)

    monkeypatch.setattr(grade_service, "grade_audio", failing)
    seeded = seed_path_items(client)
    _confirmed_grader(client, origin)
    assert _enable(client, seeded, GRADER).status_code == 200
    assert _install(client, ITEM_TYPE)["state"] == "confirmed"
    item_id = _read_aloud_item(client, seeded)
    file_id = upload(client, seeded.subject_id, item_id, GAP_RECORDING, "audio/wav").json()["file_id"]
    session_id = open_session(client, seeded.subject_id, item_id)
    response = submit(client, seeded.subject_id, session_id, item_id, {"files": [file_id]})
    assert response.status_code == 200, response.text
    assert (response.json()["grade"], response.json()["grade_error"]) == (None, message)
    conn = sqlite3.connect(database_path(test_settings.home, seeded.subject_id))
    try:
        counts = conn.execute("SELECT (SELECT COUNT(*) FROM input WHERE item_id = ?), (SELECT COUNT(*) FROM grade)", (item_id,)).fetchone()
        linked = conn.execute("SELECT COUNT(*) FROM input_file WHERE id = ? AND input_id IS NOT NULL", (file_id,)).fetchone()
    finally:
        conn.close()
    assert tuple(counts) == (1, 0)
    assert linked[0] == 1


def test_opened_item_names_its_grader(client: TestClient, origin: dict[str, str]) -> None:
    seeded = seed_path_items(client)
    _confirmed_grader(client, origin)
    assert _enable(client, seeded, GRADER).status_code == 200
    assert _install(client, ITEM_TYPE)["state"] == "confirmed"
    item_id = _read_aloud_item(client, seeded)
    opened = call(client, "open_item", {"subject_id": seeded.subject_id, "item_id": item_id, "context": "practice", "device": "computer"})
    assert opened["item"]["audio_grader"] == f"{GRADER}@1"
    assert (opened["item"]["accepts_files"], opened["item"]["host_submit"]) == (True, True)
