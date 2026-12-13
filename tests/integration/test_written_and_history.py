from typing import Any

from fastapi.testclient import TestClient

from tests.integration.corpus_api import call
from tests.integration.session_seeds import seed_session

TIMES = ["2026-12-07T08:30:00-03:00", "2026-12-07T08:05:00-03:00", "2026-12-07T08:45:00-03:00"]


def _written(client: TestClient, subject_id: str, unit_id: str, kind: str, text: str, at: str) -> dict[str, Any]:
    body = {"subject_id": subject_id, "unit_id": unit_id, "kind": kind, "text": text, "started_at": at, "seconds": 60}
    return call(client, "submit_written", body)


def _answer(client: TestClient, subject_id: str, session_id: str, item_id: str, at: str) -> None:
    body = {"subject_id": subject_id, "session_id": session_id, "item_id": item_id, "context": "review",
            "content": {"selected": [0]}, "started_at": at, "seconds": 7}
    call(client, "submit_input", body)


def test_summary_and_debate_are_stored_with_unit(client: TestClient) -> None:
    seeded = seed_session(client)
    unit = seeded.leaves[0]
    _written(client, seeded.subject_id, unit, "summary", "Un hidalgo vive en la Mancha.", TIMES[1])
    _written(client, seeded.subject_id, unit, "debate", "Prefiero pedir tapas.", TIMES[0])
    history = call(client, "get_input_history", {"subject_id": seeded.subject_id, "unit_id": unit})["inputs"]
    assert [(e["kind"], e["content"]["text"], e["at"], e["unit_id"], e["item_id"]) for e in history] == [
        ("summary", "Un hidalgo vive en la Mancha.", TIMES[1], unit, None),
        ("debate", "Prefiero pedir tapas.", TIMES[0], unit, None),
    ]
    assert all(e["context"] == "practice" and e["grades"] == [] and e["files"] == [] for e in history)
    assert history[0]["source_link"]["source_id"]


def test_history_is_in_time_order(client: TestClient) -> None:
    seeded = seed_session(client)
    session_id = call(client, "get_today", {"subject_id": seeded.subject_id, "device": "computer"})["session_id"]
    choice = seeded.item_ids[2]
    for at in TIMES:
        _answer(client, seeded.subject_id, session_id, choice, at)
    history = call(client, "get_input_history", {"subject_id": seeded.subject_id, "item_id": choice})["inputs"]
    assert [e["at"] for e in history] == sorted(TIMES)
    assert all(e["grades"][0]["rating"] == 1 and e["source_link"]["item_id"] == choice for e in history)


def test_written_text_limits_and_unknown_unit(client: TestClient) -> None:
    seeded = seed_session(client)
    body = {"subject_id": seeded.subject_id, "unit_id": seeded.leaves[0], "kind": "summary", "text": "x",
            "started_at": TIMES[0], "seconds": 1}
    assert client.post("/api/v1/submit_written", json=body | {"text": ""}).status_code == 422
    assert client.post("/api/v1/submit_written", json=body | {"text": "x" * 50_001}).status_code == 422
    assert client.post("/api/v1/submit_written", json=body | {"kind": "recall"}).status_code == 422
    assert client.post("/api/v1/submit_written", json=body | {"unit_id": "nope"}).status_code == 404
    assert client.post("/api/v1/get_input_history", json={"subject_id": seeded.subject_id}).status_code == 422
