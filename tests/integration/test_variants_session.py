import sqlite3
from typing import Any

from fastapi.testclient import TestClient

from organon.settings import Settings
from organon.store.db import database_path
from tests.integration.corpus_api import call
from tests.integration.item_seeds import PATH_ID
from tests.integration.session_seeds import QUOTE_PLACE, Seeded, seed_path_items

STARTED_AT = "2026-12-07T08:00:05-03:00"
DAY_ONE = "2026-12-07T08:00:00-03:00"
DAY_FORTY = "2027-01-16T08:00:00-03:00"
TEMPLATE = {"params": {"a": {"kind": "int", "min": 2, "max": 99}, "b": {"kind": "int", "min": 2, "max": 99}}}


def _template_item(seeded: Seeded, **changes: Any) -> dict[str, Any]:
    item = {
        "type": "numeric@1",
        "unit_id": seeded.leaves[0],
        "template": TEMPLATE,
        "body": {"prompt": "How many metres are {{a}} plus {{b}}?", "unit": "m"},
        "answer": {"value": "{{= a+b}}", "unit": "m"},
        "citations": [{"passage_id": seeded.passages[0], "quote": QUOTE_PLACE}],
    }
    return item | changes


def _add(client: TestClient, seeded: Seeded, item: dict[str, Any]) -> str:
    body = {"subject_id": seeded.subject_id, "path_id": PATH_ID, "items": [item]}
    return call(client, "add_items", body)["item_ids"][0]


def _day(client: TestClient, seeded: Seeded, now: str, item_id: str) -> tuple[str, dict[str, Any]]:
    call(client, "_test/clock", {"now": now})
    call(client, "_test/prebuild", {"subject_id": seeded.subject_id, "path_id": PATH_ID})
    today = call(client, "get_today", {"subject_id": seeded.subject_id, "device": "computer"})
    return today["session_id"], next(item for item in today["items"] if item["item_id"] == item_id)


def _submit(client: TestClient, seeded: Seeded, session_id: str, item_id: str, value: str) -> dict[str, Any]:
    body = {"subject_id": seeded.subject_id, "session_id": session_id, "item_id": item_id, "context": "review",
            "content": {"value": value}, "started_at": STARTED_AT, "seconds": 7}
    response = client.post("/api/v1/submit_input", json=body)
    assert response.status_code == 200, response.text
    return response.json()


def _sum(variant: dict[str, Any]) -> str:
    return f"{variant['a'] + variant['b']} m"


def _rows(settings: Settings, subject_id: str, query: str, *values: Any) -> list[tuple[Any, ...]]:
    conn = sqlite3.connect(database_path(settings.home, subject_id))
    try:
        return conn.execute(query, values).fetchall()
    finally:
        conn.close()


def test_one_schedule_row_for_template(client: TestClient, test_settings: Settings) -> None:
    seeded = seed_path_items(client)
    item_id = _add(client, seeded, _template_item(seeded))
    first_session, first = _day(client, seeded, DAY_ONE, item_id)
    _submit(client, seeded, first_session, item_id, _sum(first["variant"]))
    second_session, second = _day(client, seeded, DAY_FORTY, item_id)
    _submit(client, seeded, second_session, item_id, _sum(second["variant"]))
    assert first["variant"] != second["variant"]
    assert first["body"]["prompt"] != second["body"]["prompt"]
    assert _rows(test_settings, seeded.subject_id, "SELECT count(*) FROM item_schedule WHERE item_id = ?", item_id) == [(1,)]
    variants = _rows(test_settings, seeded.subject_id, "SELECT count(DISTINCT variant_json) FROM input WHERE item_id = ?", item_id)
    assert variants == [(2,)]
    schedule = call(client, "get_item_schedule", {"subject_id": seeded.subject_id, "item_id": item_id})
    assert schedule["reps"] == 2


def test_answer_rendered_with_variant(client: TestClient) -> None:
    seeded = seed_path_items(client)
    item_id = _add(client, seeded, _template_item(seeded))
    session_id, shown = _day(client, seeded, DAY_ONE, item_id)
    variant = shown["variant"]
    assert f"{variant['a']} plus {variant['b']}" in shown["body"]["prompt"]
    wrong = _submit(client, seeded, session_id, item_id, f"{variant['a'] + variant['b'] + 1} m")
    assert wrong["grade"]["score"] == 0.0
    assert wrong["correct_answer"]["value"] == variant["a"] + variant["b"]
    right = _submit(client, seeded, session_id, item_id, _sum(variant))
    assert right["grade"]["score"] == 1.0


def test_answer_of_another_variant_scores_zero(client: TestClient) -> None:
    seeded = seed_path_items(client)
    item_id = _add(client, seeded, _template_item(seeded))
    first_session, first = _day(client, seeded, DAY_ONE, item_id)
    _submit(client, seeded, first_session, item_id, _sum(first["variant"]))
    second_session, second = _day(client, seeded, DAY_FORTY, item_id)
    stale = _submit(client, seeded, second_session, item_id, _sum(first["variant"]))
    assert stale["grade"]["score"] == 0.0
    assert _submit(client, seeded, second_session, item_id, _sum(second["variant"]))["grade"]["score"] == 1.0


def test_template_item_in_open_item_session_has_variant(client: TestClient) -> None:
    seeded = seed_path_items(client)
    item_id = _add(client, seeded, _template_item(seeded))
    opened = call(client, "open_item", {"subject_id": seeded.subject_id, "item_id": item_id, "context": "practice",
                                        "device": "computer"})
    variant = opened["item"]["variant"]
    assert f"{variant['a']} plus {variant['b']}" in opened["item"]["body"]["prompt"]
    graded = _submit_in(client, seeded, opened["session_id"], item_id, _sum(variant), "practice")
    assert graded["grade"]["score"] == 1.0


def _submit_in(client: TestClient, seeded: Seeded, session_id: str, item_id: str, value: str, context: str) -> dict[str, Any]:
    body = {"subject_id": seeded.subject_id, "session_id": session_id, "item_id": item_id, "context": context,
            "content": {"value": value}, "started_at": STARTED_AT, "seconds": 7}
    return call(client, "submit_input", body)


def test_plain_items_have_no_variant(client: TestClient) -> None:
    seeded = seed_path_items(client)
    call(client, "_test/clock", {"now": DAY_ONE})
    call(client, "_test/prebuild", {"subject_id": seeded.subject_id, "path_id": PATH_ID})
    today = call(client, "get_today", {"subject_id": seeded.subject_id, "device": "computer"})
    assert all(item.get("variant") is None for item in today["items"])


def test_unknown_placeholder_rejected_with_the_template_field(client: TestClient) -> None:
    seeded = seed_path_items(client)
    item = _template_item(seeded, body={"prompt": "{{zz}}", "unit": "m"})
    response = client.post("/api/v1/add_items", json={"subject_id": seeded.subject_id, "path_id": PATH_ID, "items": [item]})
    assert response.status_code == 422
    assert response.json()["errors"][0]["field"].startswith("items[0].template")


def test_rendered_variant_must_pass_the_item_schema(client: TestClient) -> None:
    seeded = seed_path_items(client)
    item = _template_item(seeded, answer={"value": "{{unit}}", "unit": "m"},
                          template={"params": {"unit": {"kind": "choice", "values": ["m", "km"]}}})
    response = client.post("/api/v1/add_items", json={"subject_id": seeded.subject_id, "path_id": PATH_ID, "items": [item]})
    assert response.status_code == 422
    error = response.json()["errors"][0]
    assert (error["field"], error["code"]) == ("items[0].template", "schema_violation")


def test_bad_template_shape_rejected(client: TestClient) -> None:
    seeded = seed_path_items(client)
    item = _template_item(seeded, template={"params": {"a": {"kind": "int", "min": 5, "max": 1}}})
    response = client.post("/api/v1/add_items", json={"subject_id": seeded.subject_id, "path_id": PATH_ID, "items": [item]})
    assert response.status_code == 422


def test_get_item_shows_the_template(client: TestClient) -> None:
    seeded = seed_path_items(client)
    item_id = _add(client, seeded, _template_item(seeded))
    detail = call(client, "get_item", {"subject_id": seeded.subject_id, "item_id": item_id})
    assert detail["template"] == TEMPLATE
    plain = call(client, "get_item", {"subject_id": seeded.subject_id, "item_id": seeded.item_ids[0]})
    assert plain["template"] is None
