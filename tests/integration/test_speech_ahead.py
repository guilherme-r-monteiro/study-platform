import sqlite3
from typing import Any

import pytest
from fastapi.testclient import TestClient

from organon.settings import Settings
from organon.store.db import database_path, subject_dir
from tests.integration.corpus_api import call
from tests.integration.item_seeds import PATH_ID
from tests.integration.session_seeds import SESSION_NOW, seed_path_items


pytestmark = pytest.mark.usefixtures("no_wakeups")


def _rows(settings: Settings, subject_id: str, query: str, *values: Any) -> list[tuple[Any, ...]]:
    conn = sqlite3.connect(database_path(settings.home, subject_id))
    try:
        return conn.execute(query, values).fetchall()
    finally:
        conn.close()


def _speech_rows(settings: Settings, subject_id: str) -> list[tuple[str, str | None]]:
    return _rows(
        settings,
        subject_id,
        "SELECT n.id, s.path FROM narration n LEFT JOIN speech_file s ON s.key = n.speech_key ORDER BY n.rowid",
    )


def _prebuild(client: TestClient, subject_id: str) -> None:
    call(client, "_test/clock", {"now": SESSION_NOW})
    call(client, "_test/prebuild", {"subject_id": subject_id, "path_id": PATH_ID})


def test_prebuild_ends_with_speech_for_each_narration(client: TestClient, test_settings: Settings) -> None:
    seeded = seed_path_items(client)
    texts = ["Primera frase.", "Segunda frase.", "Tercera frase."]
    for item_id, text in zip(seeded.item_ids, texts, strict=False):
        call(client, "put_narration", {"subject_id": seeded.subject_id, "item_id": item_id, "text": text})
    call(client, "put_narration", {"subject_id": seeded.subject_id, "unit_id": seeded.leaves[1], "text": "Unidad dos."})
    _prebuild(client, seeded.subject_id)
    rows = _speech_rows(test_settings, seeded.subject_id)
    assert len(rows) == 4
    for _, path in rows:
        assert path is not None
        assert (subject_dir(test_settings.home, seeded.subject_id) / path).is_file()


def test_prebuild_skips_narrations_that_already_have_speech(client: TestClient, test_settings: Settings) -> None:
    seeded = seed_path_items(client)
    call(client, "put_narration", {"subject_id": seeded.subject_id, "item_id": seeded.item_ids[0], "text": "Hola."})
    call(client, "_test/run_jobs", {})
    before = _rows(test_settings, seeded.subject_id, "SELECT count(*) FROM job WHERE kind = 'speech'")
    _prebuild(client, seeded.subject_id)
    after = _rows(test_settings, seeded.subject_id, "SELECT count(*) FROM job WHERE kind = 'speech'")
    assert before == after

