from fastapi.testclient import TestClient

from tests.integration.corpus_api import call
from tests.integration.item_seeds import PATH_ID
from tests.integration.session_seeds import seed_session


def _flags(client: TestClient, subject_id: str, state: str) -> list[dict[str, object]]:
    return call(client, "list_flags", {"subject_id": subject_id, "path_id": PATH_ID, "state": state})["flags"]


def _today_ids(client: TestClient, subject_id: str) -> set[str]:
    today = call(client, "get_today", {"subject_id": subject_id, "device": "computer"})
    return {entry["item_id"] for entry in today["items"] + today["pretest"]}


def test_open_flags_until_handled(client: TestClient) -> None:
    seeded = seed_session(client)
    target = seeded.item_ids[2]
    flag_id = call(client, "flag_item", {"subject_id": seeded.subject_id, "item_id": target, "reason": "wrong"})["flag_id"]
    call(client, "_test/run_jobs", {})
    assert [(f["flag_id"], f["item_id"], f["reason"]) for f in _flags(client, seeded.subject_id, "open")] == [
        (flag_id, target, "wrong")
    ]
    assert target not in _today_ids(client, seeded.subject_id)
    handled = call(client, "handle_flag", {"subject_id": seeded.subject_id, "flag_id": flag_id,
                                           "action": "kept", "note": "correct"})
    assert handled["action"] == "kept" and handled["handled_at"]
    assert _flags(client, seeded.subject_id, "open") == []
    assert [f["flag_id"] for f in _flags(client, seeded.subject_id, "handled")] == [flag_id]


def test_handling_twice_is_a_conflict_and_unknown_flag_is_404(client: TestClient) -> None:
    seeded = seed_session(client)
    flag_id = call(client, "flag_item", {"subject_id": seeded.subject_id, "item_id": seeded.item_ids[0],
                                         "reason": "typo"})["flag_id"]
    body = {"subject_id": seeded.subject_id, "flag_id": flag_id, "action": "fixed", "note": "done"}
    call(client, "handle_flag", body)
    again = client.post("/api/v1/handle_flag", json=body)
    assert again.status_code == 409 and again.json()["errors"][0]["code"] == "flag_already_handled"
    assert client.post("/api/v1/handle_flag", json=body | {"flag_id": "f-none"}).status_code == 404


def test_retired_flag_leaves_weak_points_and_confidence_is_required(client: TestClient) -> None:
    seeded = seed_session(client)
    today = call(client, "get_today", {"subject_id": seeded.subject_id, "device": "computer"})
    choice = seeded.item_ids[2]
    answer = {"subject_id": seeded.subject_id, "session_id": today["session_id"], "item_id": choice,
              "context": "test", "content": {"selected": [0]}, "started_at": "2026-12-07T08:12:00-03:00", "seconds": 9}
    refused = client.post("/api/v1/submit_input", json=answer)
    assert refused.status_code == 422
    assert refused.json()["errors"][0] == {"field": "confidence", "code": "confidence_required",
                                           "message": refused.json()["errors"][0]["message"]}
    call(client, "submit_input", answer | {"confidence": "not_sure"})
    weak = {"subject_id": seeded.subject_id, "path_id": PATH_ID}
    assert [(p["item_id"], p["wrong"], p["answered"]) for p in call(client, "get_weak_points", weak)["items"]] == [
        (choice, 1, 1)
    ]
    flag_id = call(client, "flag_item", {"subject_id": seeded.subject_id, "item_id": choice, "reason": "x"})["flag_id"]
    assert call(client, "get_weak_points", weak)["items"] == []
    call(client, "handle_flag", {"subject_id": seeded.subject_id, "flag_id": flag_id, "action": "retired", "note": "n"})
    assert call(client, "get_weak_points", weak)["items"] == []
    history = call(client, "get_input_history", {"subject_id": seeded.subject_id, "item_id": choice})["inputs"]
    assert history[0]["confidence"] == "not_sure"
