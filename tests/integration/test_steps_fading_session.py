import json
import sqlite3
from typing import Any

from fastapi.testclient import TestClient

from organon.settings import Settings
from organon.store.db import database_path
from tests.integration.corpus_api import call
from tests.integration.item_seeds import PATH_ID
from tests.integration.session_seeds import QUOTE_PLACE, Seeded, seed_path_items

STARTED_AT = "2026-12-07T08:00:05-03:00"
FIRST_DAY = "2026-12-07T08:00:00-03:00"
SECOND_DAY = "2026-12-20T08:00:00-03:00"
STEPS_BODY = {
    "prompt": "Lea y responda",
    "fading": {"after_correct": 2},
    "steps": [
        {"step_id": "s1", "prompt": "Primera palabra", "input_kind": "text", "solution": "En"},
        {"step_id": "s2", "prompt": "Región", "input_kind": "text", "solution": "la Mancha"},
    ],
}
STEPS_ANSWER = {
    "steps": [
        {"step_id": "s1", "recipe": "text", "answer": {"accepted": ["En"]}},
        {"step_id": "s2", "recipe": "text", "answer": {"accepted": ["la Mancha", "Mancha"]}},
    ]
}


def _answer(s1: str, s2: str) -> dict[str, Any]:
    return {"steps": [{"step_id": "s1", "given": {"text": s1}}, {"step_id": "s2", "given": {"text": s2}}]}


def _steps_item(client: TestClient, seeded: Seeded, body: dict[str, Any]) -> str:
    item = {
        "type": "steps@1", "unit_id": seeded.leaves[0], "body": body, "answer": STEPS_ANSWER,
        "citations": [{"passage_id": seeded.passages[0], "quote": QUOTE_PLACE}],
    }
    return call(client, "add_items", {"subject_id": seeded.subject_id, "path_id": PATH_ID, "items": [item]})["item_ids"][0]


def _day(client: TestClient, seeded: Seeded, now: str) -> dict[str, Any]:
    call(client, "_test/clock", {"now": now})
    call(client, "_test/prebuild", {"subject_id": seeded.subject_id, "path_id": PATH_ID})
    return call(client, "get_today", {"subject_id": seeded.subject_id, "device": "computer"})


def _review(client: TestClient, seeded: Seeded, session_id: str, item_id: str, content: dict[str, Any]) -> dict[str, Any]:
    body = {"subject_id": seeded.subject_id, "session_id": session_id, "item_id": item_id, "context": "review",
            "content": content, "started_at": STARTED_AT, "seconds": 5}
    return call(client, "submit_input", body)


def _body_of(session: dict[str, Any], item_id: str) -> dict[str, Any]:
    return next(item["body"] for item in session["items"] if item["item_id"] == item_id)


def test_step_scores_stored(client: TestClient, test_settings: Settings) -> None:
    seeded = seed_path_items(client)
    item_id = _steps_item(client, seeded, STEPS_BODY)
    session = _day(client, seeded, FIRST_DAY)
    graded = _review(client, seeded, session["session_id"], item_id, _answer("En", "Castilla"))
    assert graded["grade"]["score"] == 0.5
    conn = sqlite3.connect(database_path(test_settings.home, seeded.subject_id))
    try:
        stored = conn.execute(
            "SELECT g.steps_json FROM grade g JOIN input i ON i.id = g.input_id WHERE i.item_id = ?", (item_id,)
        ).fetchone()[0]
    finally:
        conn.close()
    steps = json.loads(stored)
    assert [(step["step_id"], step["score"]) for step in steps] == [("s1", 1.0), ("s2", 0.0)]


def test_solution_hidden_in_next_session(client: TestClient) -> None:
    seeded = seed_path_items(client)
    item_id = _steps_item(client, seeded, STEPS_BODY)
    first = _day(client, seeded, FIRST_DAY)
    assert _body_of(first, item_id)["hidden_solutions"] == []
    _review(client, seeded, first["session_id"], item_id, _answer("En", "Castilla"))
    second = _day(client, seeded, SECOND_DAY)
    assert _body_of(second, item_id)["hidden_solutions"] == []
    _review(client, seeded, second["session_id"], item_id, _answer("En", "Castilla"))
    third = _day(client, seeded, "2027-01-20T08:00:00-03:00")
    assert _body_of(third, item_id)["hidden_solutions"] == ["s1"]
    again = call(client, "get_session", {"subject_id": seeded.subject_id, "session_id": third["session_id"]})
    assert _body_of(again, item_id)["hidden_solutions"] == ["s1"]


def test_body_without_fading_has_no_hidden_solutions(client: TestClient) -> None:
    seeded = seed_path_items(client)
    item_id = _steps_item(client, seeded, {key: value for key, value in STEPS_BODY.items() if key != "fading"})
    session = _day(client, seeded, FIRST_DAY)
    assert "hidden_solutions" not in _body_of(session, item_id)
