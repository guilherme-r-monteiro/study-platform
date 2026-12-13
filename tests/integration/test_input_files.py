import sqlite3
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from organon.ops import input_files
from organon.settings import Settings
from organon.store.db import database_path
from tests.integration.corpus_api import QUIJOTE
from tests.integration.rubric_seeds import (
    CORPUS,
    PNG,
    open_session,
    seed_rubric_item,
    sha256_of,
    submit,
    upload,
    uploaded_id,
)

MIDI_BYTES = b"MThd" + bytes([0, 0, 0, 6, 0, 0, 0, 1, 0, 96]) + b"MTrk" + bytes([0, 0, 0, 12, 0, 0x90, 60, 64, 96, 0x80, 60, 64, 0, 0xFF, 0x2F, 0])
MEDIA_FILES = [
    (PNG, "image/png"),
    (CORPUS / "es-quijote-20s.mp4", "video/mp4"),
    (CORPUS / "es-recall-6s.wav", "audio/wav"),
]


def _rows(settings: Settings, subject_id: str, query: str, *values: Any) -> list[tuple[Any, ...]]:
    conn = sqlite3.connect(database_path(settings.home, subject_id))
    try:
        return conn.execute(query, values).fetchall()
    finally:
        conn.close()


def test_upload_stores_file_and_hash(client: TestClient, test_settings: Settings) -> None:
    seeded, item_id = seed_rubric_item(client)
    response = upload(client, seeded.subject_id, item_id)
    assert response.status_code == 200, response.text
    out = response.json()
    assert (out["media_type"], out["bytes"], out["sha256"]) == ("image/png", PNG.stat().st_size, sha256_of(PNG))
    stored = test_settings.home / "subjects" / seeded.subject_id / "files" / "inputs" / f"{out['file_id']}.png"
    assert sha256_of(stored) == out["sha256"]
    assert client.get(out["url"]).content == PNG.read_bytes()
    row = _rows(test_settings, seeded.subject_id, "SELECT input_id, sha256 FROM input_file WHERE id = ?", out["file_id"])
    assert row == [(None, out["sha256"])]


def test_each_media_kind_is_stored_with_its_type(client: TestClient, tmp_path: Path) -> None:
    seeded, item_id = seed_rubric_item(client)
    midi = tmp_path / "note.mid"
    midi.write_bytes(MIDI_BYTES)
    for path, expected in [*MEDIA_FILES, (midi, "audio/midi")]:
        out = upload(client, seeded.subject_id, item_id, path, "application/octet-stream").json()
        assert (out["media_type"], out["sha256"]) == (expected, sha256_of(path))
        assert client.get(out["url"]).content == path.read_bytes()


def test_text_file_is_refused(client: TestClient) -> None:
    seeded, item_id = seed_rubric_item(client)
    response = upload(client, seeded.subject_id, item_id, QUIJOTE, "image/png")
    assert response.status_code == 422
    assert response.json()["errors"][0]["code"] == "unsupported_media_type"


def test_oversize_file_is_refused_and_not_kept(client: TestClient, test_settings: Settings, monkeypatch: pytest.MonkeyPatch) -> None:
    seeded, item_id = seed_rubric_item(client)
    monkeypatch.setattr(input_files, "MAX_FILE_BYTES", 1000)
    response = upload(client, seeded.subject_id, item_id)
    assert response.status_code == 422 and response.json()["errors"][0]["code"] == "file_too_large"
    folder = test_settings.home / "subjects" / seeded.subject_id / "files" / "inputs"
    assert list(folder.glob("*.png")) == []


def test_unknown_item_is_refused(client: TestClient) -> None:
    seeded, _ = seed_rubric_item(client)
    response = upload(client, seeded.subject_id, "it-missing")
    assert response.status_code == 404 and response.json()["errors"][0]["code"] == "unknown_item"


def test_submit_links_files(client: TestClient, test_settings: Settings) -> None:
    seeded, item_id = seed_rubric_item(client)
    file_id = uploaded_id(client, seeded.subject_id, item_id)
    session_id = open_session(client, seeded.subject_id, item_id)
    content = {"levels": {"layout": 1, "labels": 1}, "files": [file_id]}
    first = submit(client, seeded.subject_id, session_id, item_id, content)
    assert first.status_code == 200, first.text
    linked = _rows(test_settings, seeded.subject_id, "SELECT input_id FROM input_file WHERE id = ?", file_id)
    assert linked == [(first.json()["input_id"],)]
    second = submit(client, seeded.subject_id, session_id, item_id, content)
    assert second.status_code == 422
    assert second.json()["errors"][0]["field"] == "content.files[0]"


def test_unknown_file_id_is_refused(client: TestClient) -> None:
    seeded, item_id = seed_rubric_item(client)
    session_id = open_session(client, seeded.subject_id, item_id)
    response = submit(client, seeded.subject_id, session_id, item_id, {"levels": {"layout": 1, "labels": 1}, "files": ["if-nothing"]})
    assert response.status_code == 422
    assert response.json()["errors"][0] == {"field": "content.files[0]", "code": "schema_violation", "message": "no uploaded file if-nothing"}


def test_submit_without_a_file_is_refused(client: TestClient) -> None:
    seeded, item_id = seed_rubric_item(client)
    session_id = open_session(client, seeded.subject_id, item_id)
    response = submit(client, seeded.subject_id, session_id, item_id, {"levels": {"layout": 1, "labels": 1}, "files": []})
    assert response.status_code == 422 and response.json()["errors"][0]["field"] == "content.files"


def test_history_lists_the_files_of_an_input(client: TestClient) -> None:
    seeded, item_id = seed_rubric_item(client)
    file_id = uploaded_id(client, seeded.subject_id, item_id)
    session_id = open_session(client, seeded.subject_id, item_id)
    submit(client, seeded.subject_id, session_id, item_id, {"levels": {"layout": 2, "labels": 1}, "files": [file_id]})
    history = client.post("/api/v1/get_input_history", json={"subject_id": seeded.subject_id, "item_id": item_id}).json()["inputs"]
    assert [(f["file_id"], f["media_type"]) for f in history[0]["files"]] == [(file_id, "image/png")]
    assert client.get(history[0]["files"][0]["url"]).status_code == 200
