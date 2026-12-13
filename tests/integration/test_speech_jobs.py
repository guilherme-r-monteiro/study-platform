import sqlite3
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from organon.settings import Settings
from organon.store.db import database_path, subject_dir
from tests.integration.corpus_api import add_markdown, call, outline_leaves
from tests.integration.item_seeds import PATH_ID, seeded_path

TEXT = "En un lugar de la **Mancha**, de cuyo nombre no quiero acordarme."
OTHER = "Capítulo dos. El hidalgo sale de su casa."


pytestmark = pytest.mark.usefixtures("no_wakeups")


def _rows(settings: Settings, subject_id: str, query: str, *values: Any) -> list[tuple[Any, ...]]:
    conn = sqlite3.connect(database_path(settings.home, subject_id))
    try:
        return conn.execute(query, values).fetchall()
    finally:
        conn.close()


def _files(settings: Settings, subject_id: str) -> list[Path]:
    return sorted((subject_dir(settings.home, subject_id) / "files" / "speech").glob("*.m4a"))


def _put(client: TestClient, subject_id: str, item_id: str, text: str) -> dict[str, Any]:
    return call(client, "put_narration", {"subject_id": subject_id, "item_id": item_id, "text": text})


def test_same_text_makes_one_file(client: TestClient, test_settings: Settings) -> None:
    subject_id, _, item_ids = seeded_path(client)
    first = _put(client, subject_id, item_ids[0], TEXT)
    second = _put(client, subject_id, item_ids[1], TEXT)
    call(client, "_test/run_jobs", {})
    assert first["speech_key"] == second["speech_key"]
    assert len(_files(test_settings, subject_id)) == 1
    rows = _rows(test_settings, subject_id, "SELECT key, voice, language, model FROM speech_file")
    assert rows == [(first["speech_key"], "ef_dora", "es", "fake-1")]
    keys = _rows(test_settings, subject_id, "SELECT speech_key FROM narration")
    assert keys == [(first["speech_key"],)] * 2


def test_put_narration_returns_null_job_when_cached(client: TestClient) -> None:
    subject_id, _, item_ids = seeded_path(client)
    first = _put(client, subject_id, item_ids[0], TEXT)
    assert first["job_id"] is not None
    call(client, "_test/run_jobs", {})
    second = _put(client, subject_id, item_ids[1], TEXT)
    assert second["job_id"] is None
    assert second["speech_key"] == first["speech_key"]


def test_get_narration_gives_speech_url_and_source_link(client: TestClient) -> None:
    subject_id, units, item_ids = seeded_path(client)
    stored = _put(client, subject_id, item_ids[0], TEXT)
    call(client, "_test/run_jobs", {})
    shown = call(client, "get_narration", {"subject_id": subject_id, "narration_id": stored["narration_id"]})
    assert shown["text"] == TEXT
    assert (shown["item_id"], shown["unit_id"]) == (item_ids[0], None)
    assert (shown["voice"], shown["language"]) == ("ef_dora", "es")
    assert shown["seconds"] > 1
    assert shown["speech_url"] == f"/media/{subject_id}/speech/{stored['speech_key']}.m4a"
    assert shown["source_link"]["unit_id"] == units[0]
    heard = client.get(shown["speech_url"], headers={"Range": "bytes=0-99"})
    assert heard.status_code == 206
    assert heard.headers["content-type"] == "audio/mp4"


def test_narration_without_file_has_no_speech_url(client: TestClient, test_settings: Settings) -> None:
    subject_id, _, item_ids = seeded_path(client)
    stored = _put(client, subject_id, item_ids[0], TEXT)
    shown = call(client, "get_narration", {"subject_id": subject_id, "narration_id": stored["narration_id"]})
    assert (shown["speech_url"], shown["seconds"]) == (None, None)
    assert shown["speech_key"] == stored["speech_key"]


def test_changed_text_gets_a_new_key(client: TestClient) -> None:
    subject_id, _, item_ids = seeded_path(client)
    first = _put(client, subject_id, item_ids[0], TEXT)
    second = _put(client, subject_id, item_ids[0], OTHER)
    assert first["narration_id"] == second["narration_id"]
    assert first["speech_key"] != second["speech_key"]


def test_path_voice_is_used(client: TestClient) -> None:
    subject_id, _, item_ids = seeded_path(client)
    call(
        client,
        "update_path_settings",
        {"subject_id": subject_id, "path_id": PATH_ID, "voice": {"voice": "em_alex", "language": "es"}},
    )
    stored = _put(client, subject_id, item_ids[0], TEXT)
    shown = call(client, "get_narration", {"subject_id": subject_id, "narration_id": stored["narration_id"]})
    assert shown["voice"] == "em_alex"


def test_language_without_voice_is_refused_and_nothing_is_stored(client: TestClient, test_settings: Settings) -> None:
    subject_id = call(client, "create_subject", {"title": "Klingon", "language": "xx"})["subject_id"]
    source_id, _ = add_markdown(client, subject_id)
    unit_id = outline_leaves(client, subject_id, source_id)[0]["unit_id"]
    response = client.post("/api/v1/put_narration", json={"subject_id": subject_id, "unit_id": unit_id, "text": "qapla"})
    assert (response.status_code, response.json()["errors"][0]["code"]) == (422, "voice_not_available")
    assert _rows(test_settings, subject_id, "SELECT count(*) FROM narration") == [(0,)]


def test_narration_with_only_code_is_refused(client: TestClient, test_settings: Settings) -> None:
    subject_id, _, item_ids = seeded_path(client)
    body = {"subject_id": subject_id, "item_id": item_ids[0], "text": "```\ncode\n```"}
    response = client.post("/api/v1/put_narration", json=body)
    assert response.status_code == 422
    assert _rows(test_settings, subject_id, "SELECT count(*) FROM narration") == [(0,)]


def test_list_narrations_follows_the_path_order(client: TestClient) -> None:
    subject_id, units, item_ids = seeded_path(client)
    second = _put(client, subject_id, item_ids[1], OTHER)
    first = _put(client, subject_id, item_ids[0], TEXT)
    unit = call(client, "put_narration", {"subject_id": subject_id, "unit_id": units[0], "text": "Resumen"})
    listed = call(client, "list_narrations", {"subject_id": subject_id, "path_id": PATH_ID})
    order = [entry["narration_id"] for entry in listed["narrations"]]
    assert order == [unit["narration_id"], first["narration_id"], second["narration_id"]]
    page = call(client, "list_narrations", {"subject_id": subject_id, "path_id": PATH_ID, "limit": 2})
    assert len(page["narrations"]) == 2 and page["next_cursor"] is not None
    rest = call(
        client,
        "list_narrations",
        {"subject_id": subject_id, "path_id": PATH_ID, "limit": 2, "cursor": page["next_cursor"]},
    )
    assert [entry["narration_id"] for entry in rest["narrations"]] == order[2:] and rest["next_cursor"] is None
