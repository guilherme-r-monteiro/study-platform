import json
import sqlite3
from typing import Any

from fastapi.testclient import TestClient

from organon.settings import Settings
from organon.store.db import database_path
from tests.integration.corpus_api import call
from tests.integration.item_seeds import PATH_ID
from tests.integration.session_seeds import seed_session


def _rows(settings: Settings, subject_id: str, query: str, *values: Any) -> list[tuple[Any, ...]]:
    conn = sqlite3.connect(database_path(settings.home, subject_id))
    try:
        return conn.execute(query, values).fetchall()
    finally:
        conn.close()


def test_prepared_sessions_in_path_order(client: TestClient, test_settings: Settings) -> None:
    seeded = seed_session(client)
    rows = _rows(test_settings, seeded.subject_id,
                 "SELECT device, state, day, items_json FROM prepared_session ORDER BY device")
    assert [row[:3] for row in rows] == [("computer", "ready", "2026-12-07"), ("phone", "ready", "2026-12-07")]
    for row in rows:
        assert [entry["unit_id"] for entry in json.loads(row[3])] == [seeded.leaves[0]] * 4 + [seeded.leaves[1]]


def test_add_items_triggers_prebuild(client: TestClient, test_settings: Settings) -> None:
    seeded = seed_session(client)
    item = {"type": "flashcard@1", "unit_id": seeded.leaves[0], "body": {"front": "¿Quién vivía en la Mancha?"},
            "answer": {"back": "Un hidalgo"},
            "citations": [{"passage_id": seeded.passages[0], "quote": "no ha mucho tiempo que vivía un hidalgo"}]}
    added = call(client, "add_items", {"subject_id": seeded.subject_id, "path_id": PATH_ID, "items": [item]})
    jobs = _rows(test_settings, seeded.subject_id, "SELECT args_json FROM job WHERE kind = 'prebuild'")
    assert [json.loads(args) for (args,) in jobs] == [{"path_id": PATH_ID, "days": ["2026-12-07"]}]
    call(client, "_test/run_jobs", {})
    today = call(client, "get_today", {"subject_id": seeded.subject_id, "device": "computer"})
    assert added["item_ids"][0] in [entry["item_id"] for entry in today["items"]]


def test_started_session_not_replaced(client: TestClient, test_settings: Settings) -> None:
    seeded = seed_session(client)
    call(client, "get_today", {"subject_id": seeded.subject_id, "device": "computer"})
    query = "SELECT id, state, built_at, items_json FROM prepared_session WHERE device = 'computer'"
    before = _rows(test_settings, seeded.subject_id, query)
    call(client, "_test/clock", {"now": "2026-12-07T09:00:00-03:00"})
    again = call(client, "_test/prebuild", {"subject_id": seeded.subject_id, "path_id": PATH_ID})
    assert before[0][0] in again["prepared_ids"]
    assert _rows(test_settings, seeded.subject_id, query) == before
    assert before[0][1] == "started"


def test_confusable_group_mixes_units(client: TestClient) -> None:
    seeded = seed_session(client)
    path = call(client, "get_path", {"subject_id": seeded.subject_id, "path_id": PATH_ID})
    group = {"group_id": "past", "kind": "confusable", "member_kind": "unit", "members": seeded.leaves}
    document = {"schema_version": 1, "id": PATH_ID, "title": path["title"], "goal": path["goal"],
                "time_target": path["time_target"], "units": seeded.leaves, "groups": [group]}
    assert call(client, "put_path", {"subject_id": seeded.subject_id, "document": document})["version"] == 2
    call(client, "_test/run_jobs", {})
    today = call(client, "get_today", {"subject_id": seeded.subject_id, "device": "computer"})
    first, second = seeded.leaves
    assert [entry["unit_id"] for entry in today["items"]] == [first, second, first, first, first]
