import sqlite3
from typing import Any

import pytest
from fastapi.testclient import TestClient

from organon.settings import Settings
from organon.store.db import database_path
from tests.integration.corpus_api import call
from tests.integration.item_seeds import PATH_ID, QUOTE, flashcard, seeded_path


def _rows(settings: Settings, subject_id: str, query: str, *values: Any) -> list[tuple[Any, ...]]:
    conn = sqlite3.connect(database_path(settings.home, subject_id))
    try:
        return conn.execute(query, values).fetchall()
    finally:
        conn.close()


def test_add_and_get_item_with_source_link(client: TestClient) -> None:
    subject_id, units, item_ids = seeded_path(client)
    item = call(client, "get_item", {"subject_id": subject_id, "item_id": item_ids[0]})
    assert item["item_id"].startswith("i-") and len(item["item_id"]) == 14
    assert (item["path_id"], item["unit_id"], item["type"]) == (PATH_ID, units[0], "flashcard@1")
    assert (item["status"], item["version"], item["origin"]) == ("active", 1, "agent")
    assert item["citations"][0]["quote"].startswith(QUOTE)
    assert item["citations"][0]["match_position"] == 0
    source = call(client, "get_item_source", {"subject_id": subject_id, "item_id": item_ids[0]})
    assert source["unit"]["unit_id"] == units[0]
    assert QUOTE in source["unit"]["text"]
    assert source["unit"]["source"]["origin_path"].endswith("es-quijote.md")
    assert source["unit"]["source"]["sha256"]
    assert source["citations"] == item["citations"]


def test_list_items_filters_and_pages(client: TestClient) -> None:
    subject_id, units, item_ids = seeded_path(client)
    query = {"subject_id": subject_id, "path_id": PATH_ID}
    first = call(client, "list_items", query | {"limit": 1})
    second = call(client, "list_items", query | {"limit": 1, "cursor": first["next_cursor"]})
    assert [first["items"][0]["item_id"], second["items"][0]["item_id"]] == item_ids
    assert second["next_cursor"] is None
    only = call(client, "list_items", query | {"unit_id": units[1]})["items"]
    assert [item["item_id"] for item in only] == item_ids[1:]
    call(client, "retire_item", {"subject_id": subject_id, "item_id": item_ids[0], "reason": "duplicate"})
    retired = call(client, "list_items", query | {"status": "retired"})["items"]
    assert [item["item_id"] for item in retired] == item_ids[:1]


def test_rejected_request_stores_nothing(client: TestClient, test_settings: Settings) -> None:
    subject_id, units, _ = seeded_path(client)
    good = flashcard(client, subject_id, units[0])
    bad = good | {"citations": [{**good["citations"][0], "quote": "En un lugar de la Castilla"}]}
    body = {"subject_id": subject_id, "path_id": PATH_ID, "items": [good, bad]}
    response = client.post("/api/v1/add_items", json=body)
    assert response.status_code == 422
    assert [(e["field"], e["code"]) for e in response.json()["errors"]] == [
        ("items[1].citations[0].quote", "citation_mismatch")
    ]
    assert "similarity" in response.json()["errors"][0]["message"]
    assert _rows(test_settings, subject_id, "SELECT count(*) FROM item") == [(2,)]


def test_update_keeps_id_and_old_version(client: TestClient, test_settings: Settings) -> None:
    subject_id, _, item_ids = seeded_path(client)
    key = {"subject_id": subject_id, "item_id": item_ids[0]}
    before = call(client, "get_item", key)
    updated = call(client, "update_item", key | {"answer": {"back": "C"}, "reason": "more context"})
    assert updated == {"item_id": item_ids[0], "version": 2}
    after = call(client, "get_item", key)
    assert (after["answer"], after["body"], after["citations"]) == ({"back": "C"}, before["body"], before["citations"])
    old = _rows(test_settings, subject_id, "SELECT version, answer_json, reason FROM item_version")
    assert old == [(1, '{"back": "B"}', "more context")]
    bad = client.post("/api/v1/update_item", json=key | {"body": {}, "reason": "x"})
    assert (bad.status_code, bad.json()["errors"][0]["field"]) == (422, "body")
    assert call(client, "get_item", key)["version"] == 2


def test_narration_stored_with_item_and_unit(client: TestClient, test_settings: Settings) -> None:
    subject_id, units, item_ids = seeded_path(client)
    key = {"subject_id": subject_id, "item_id": item_ids[0]}
    first = call(client, "put_narration", key | {"text": "uno"})
    second = call(client, "put_narration", key | {"text": "dos"})
    assert first["narration_id"] == second["narration_id"]
    assert first["job_id"] is not None and first["speech_key"] != second["speech_key"]
    call(client, "put_narration", {"subject_id": subject_id, "unit_id": units[1], "text": "tres"})
    joined = _rows(
        test_settings,
        subject_id,
        "SELECT n.text, i.unit_id FROM narration n JOIN item i ON i.id = n.item_id WHERE n.item_id = ?",
        item_ids[0],
    )
    assert joined == [("dos", units[0])]
    assert _rows(test_settings, subject_id, "SELECT count(*) FROM narration") == [(2,)]
    both = client.post("/api/v1/put_narration", json=key | {"unit_id": units[0], "text": "x"})
    assert both.status_code == 422
    missing = client.post("/api/v1/put_narration", json={"subject_id": subject_id, "item_id": "i-none", "text": "x"})
    assert (missing.status_code, missing.json()["errors"][0]["code"]) == (404, "unknown_item")


@pytest.mark.parametrize("cursor", ["x", "-1", "²", "١", "9" * 30, "9" * 5000, str(2**63)])
def test_list_items_rejects_a_bad_cursor(client: TestClient, cursor: str) -> None:
    subject_id, _, _ = seeded_path(client)
    body = {"subject_id": subject_id, "path_id": PATH_ID, "cursor": cursor}
    response = client.post("/api/v1/list_items", json=body)
    assert response.status_code == 422
    assert [(e["field"], e["code"]) for e in response.json()["errors"]] == [("cursor", "invalid_cursor")]


def test_list_items_accepts_the_largest_sqlite_cursor(client: TestClient) -> None:
    subject_id, _, _ = seeded_path(client)
    query = {"subject_id": subject_id, "path_id": PATH_ID, "cursor": str(2**63 - 1)}
    assert call(client, "list_items", query)["items"] == []
