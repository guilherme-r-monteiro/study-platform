from fastapi.testclient import TestClient

from tests.integration.corpus_api import call
from tests.integration.item_seeds import PATH_ID
from tests.integration.session_seeds import Seeded, seed_session


def _answer(client: TestClient, seeded: Seeded, today: dict, item_id: str, context: str, content: dict, minute: int) -> None:
    body = {"subject_id": seeded.subject_id, "session_id": today["session_id"], "item_id": item_id, "context": context,
            "content": content, "started_at": f"2026-12-07T08:{minute:02d}:00-03:00", "seconds": 8}
    if context == "test":
        body["confidence"] = "sure"
    call(client, "submit_input", body)


def _progress(client: TestClient, subject_id: str) -> list[dict]:
    return call(client, "get_progress", {"subject_id": subject_id, "path_id": PATH_ID})["parts"]


def test_parts_order_and_kinds(client: TestClient) -> None:
    seeded = seed_session(client)
    parts = _progress(client, seeded.subject_id)
    kinds = [part["kind"] for part in parts]
    assert kinds[0] == "path"
    assert kinds == sorted(kinds, key=["path", "parent", "unit"].index)
    assert [part["part_id"] for part in parts if part["kind"] == "unit"] == seeded.leaves


def test_pretest_and_flagged_are_left_out(client: TestClient) -> None:
    seeded = seed_session(client)
    today = call(client, "get_today", {"subject_id": seeded.subject_id, "device": "computer"})
    choice, typed = seeded.item_ids[2], seeded.item_ids[3]
    _answer(client, seeded, today, choice, "test", {"selected": [1]}, 10)
    before = _progress(client, seeded.subject_id)
    assert before[0]["weeks"] == [{"week": "2026-W50", "answered": 1, "correct": 1, "score": 1.0}]
    _answer(client, seeded, today, typed, "pretest", {"text": "Castilla"}, 11)
    _answer(client, seeded, today, typed, "test", {"text": "Castilla"}, 12)
    call(client, "flag_item", {"subject_id": seeded.subject_id, "item_id": typed, "reason": "wrong"})
    assert _progress(client, seeded.subject_id) == before
