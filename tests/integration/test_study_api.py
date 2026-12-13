import sqlite3
from typing import Any

from fastapi.testclient import TestClient

from organon.settings import Settings
from organon.store.db import database_path
from tests.integration.corpus_api import call
from tests.integration.session_seeds import QUOTE_PLACE, seed_session

STARTED_AT = "2026-12-07T08:00:05-03:00"


def _rows(settings: Settings, subject_id: str, query: str, *values: Any) -> list[tuple[Any, ...]]:
    conn = sqlite3.connect(database_path(settings.home, subject_id))
    try:
        return conn.execute(query, values).fetchall()
    finally:
        conn.close()


def _today(client: TestClient, subject_id: str, device: str = "computer") -> dict[str, Any]:
    return call(client, "get_today", {"subject_id": subject_id, "device": device})


def _submit(client: TestClient, subject_id: str, session_id: str, item_id: str, content: dict[str, Any],
            context: str = "review") -> Any:
    body = {"subject_id": subject_id, "session_id": session_id, "item_id": item_id, "context": context,
            "content": content, "started_at": STARTED_AT, "seconds": 7}
    if context == "test":
        body["confidence"] = "sure"
    return client.post("/api/v1/submit_input", json=body)


def test_submit_self_rated_updates_schedule_once(client: TestClient, test_settings: Settings) -> None:
    seeded = seed_session(client)
    today = _today(client, seeded.subject_id)
    card = seeded.item_ids[0]
    assert today["items"][0]["item_id"] == card and today["items"][0]["self_rated"]
    assert "answer" not in today["items"][0]
    first = _submit(client, seeded.subject_id, today["session_id"], card, {"rating": 3}).json()
    assert (first["grade"]["grader"], first["grade"]["rating"], first["requeued"]) == ("self", 3, False)
    query = "SELECT due, reps, fsrs_json FROM item_schedule WHERE item_id = ?"
    before = _rows(test_settings, seeded.subject_id, query, card)
    assert len(before) == 1 and before[0][0] > "2026-12-07T08:00:00-03:00" and before[0][1] == 1
    practice = _submit(client, seeded.subject_id, today["session_id"], card, {"rating": 1}, "test")
    assert practice.status_code == 200, practice.text
    assert _rows(test_settings, seeded.subject_id, query, card) == before
    schedule = call(client, "get_item_schedule", {"subject_id": seeded.subject_id, "item_id": card})
    assert schedule["reps"] == 1 and schedule["due"].startswith(before[0][0][:10])


def test_choice_wrong_gives_feedback_and_correct_answer(client: TestClient) -> None:
    seeded = seed_session(client)
    today = _today(client, seeded.subject_id)
    choice = seeded.item_ids[2]
    answer = _submit(client, seeded.subject_id, today["session_id"], choice, {"selected": [0]}).json()
    assert answer["grade"]["grader"] == "rule"
    assert (answer["grade"]["score"], answer["grade"]["rating"]) == (0, 1)
    assert answer["grade"]["feedback"]
    assert answer["correct_answer"] == {"correct": [1]}
    assert answer["source_link"]["unit_id"] == seeded.leaves[0] and answer["source_link"]["source_id"]
    assert answer["requeued"] is True
    remaining = call(client, "get_session", {"subject_id": seeded.subject_id, "session_id": today["session_id"]})
    assert [item["item_id"] for item in remaining["items"]].index(choice) == 3


def test_get_answer_refused_for_graded_type(client: TestClient) -> None:
    seeded = seed_session(client)
    session_id = _today(client, seeded.subject_id)["session_id"]
    body = {"subject_id": seeded.subject_id, "session_id": session_id}
    refused = client.post("/api/v1/get_answer", json=body | {"item_id": seeded.item_ids[2]})
    assert refused.status_code == 409
    assert refused.json()["errors"][0]["code"] == "answer_after_submit"
    shown = call(client, "get_answer", body | {"item_id": seeded.item_ids[0]})
    assert shown["answer"] == {"back": QUOTE_PLACE} and shown["source_link"]["unit_id"] == seeded.leaves[0]


def test_open_item_gives_one_item_session(client: TestClient, test_settings: Settings) -> None:
    seeded = seed_session(client)
    typed = seeded.item_ids[3]
    opened = call(client, "open_item", {"subject_id": seeded.subject_id, "item_id": typed, "context": "test",
                                        "device": "phone"})
    assert opened["session_id"] and opened["item"]["item_id"] == typed and opened["item"]["context"] == "test"
    answer = _submit(client, seeded.subject_id, opened["session_id"], typed, {"text": "Mancha"}, "test").json()
    assert (answer["grade"]["score"], answer["grade"]["rating"], answer["next_item"]) == (1, 3, None)
    contexts = _rows(test_settings, seeded.subject_id, "SELECT context FROM input WHERE item_id = ?", typed)
    assert contexts == [("test",)]
    missing = client.post("/api/v1/open_item", json={"subject_id": seeded.subject_id, "item_id": "i-000000000000",
                                                     "context": "test", "device": "phone"})
    assert missing.status_code == 404 and missing.json()["errors"][0]["code"] == "unknown_item"


def test_input_and_grade_rows_complete(client: TestClient, test_settings: Settings) -> None:
    seeded = seed_session(client)
    session_id = _today(client, seeded.subject_id)["session_id"]
    typed = seeded.item_ids[3]
    assert _submit(client, seeded.subject_id, session_id, typed, {"text": "Mancha"}).status_code == 200
    inputs = _rows(
        test_settings, seeded.subject_id,
        "SELECT i.kind, i.content_json, i.started_at, i.seconds, i.item_id, i.unit_id, i.context, i.session_id,"
        " g.grader, g.score, g.rating FROM input i JOIN grade g ON g.input_id = i.id",
    )
    assert inputs == [("answer", '{"text": "Mancha"}', STARTED_AT, 7, typed, seeded.leaves[0], "review", session_id,
                       "rule", 1.0, 3)]


def test_bad_inputs_are_refused(client: TestClient) -> None:
    seeded = seed_session(client)
    session_id = _today(client, seeded.subject_id)["session_id"]
    bad = _submit(client, seeded.subject_id, session_id, seeded.item_ids[2], {"selected": "one"})
    assert bad.status_code == 422
    assert (bad.json()["errors"][0]["code"], bad.json()["errors"][0]["field"]) == ("schema_violation",
                                                                                  "content.selected")
    outside = _submit(client, seeded.subject_id, session_id, "i-000000000000", {})
    assert outside.status_code == 409 and outside.json()["errors"][0]["code"] == "item_not_in_session"
