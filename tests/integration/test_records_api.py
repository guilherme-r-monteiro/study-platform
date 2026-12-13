from typing import Any

from fastapi.testclient import TestClient

from tests.integration.corpus_api import call
from tests.integration.item_seeds import PATH_ID
from tests.integration.session_seeds import Seeded, seed_session

WEEK_START_LIMIT = "2020-01-01T00:00:00+00:00"


def _answer(client: TestClient, seeded: Seeded, today: dict[str, Any], minute: int, hour: int = 8) -> None:
    body = {"subject_id": seeded.subject_id, "session_id": today["session_id"], "item_id": seeded.item_ids[2],
            "context": "test", "content": {"selected": [0]}, "confidence": "sure",
            "started_at": f"2026-12-07T{hour:02d}:{minute:02d}:00-03:00", "seconds": 8}
    call(client, "submit_input", body)


def _today(client: TestClient, seeded: Seeded) -> dict[str, Any]:
    return call(client, "get_today", {"subject_id": seeded.subject_id, "device": "computer"})


def _learner(client: TestClient, seeded: Seeded, **extra: Any) -> dict[str, Any]:
    return call(client, "get_learner_record", {"subject_id": seeded.subject_id, "path_id": PATH_ID, **extra})


def _since(client: TestClient, seeded: Seeded, since: str) -> dict[str, Any]:
    return call(client, "get_records_since", {"subject_id": seeded.subject_id, "path_id": PATH_ID, "since": since})


def _node_count(nodes: list[dict[str, Any]]) -> int:
    return sum(1 + _node_count(node.get("children", [])) for node in nodes)


def test_subject_record_counts_units_per_source(client: TestClient) -> None:
    seeded = seed_session(client)
    record = call(client, "get_subject_record", {"subject_id": seeded.subject_id})
    outline = call(client, "get_outline", {"subject_id": seeded.subject_id})["units"]
    assert record["subject"] == {"subject_id": seeded.subject_id, "title": "Spanish", "language": "es"}
    assert record["units"]["count"] == _node_count(outline)
    assert len(record["units"]["by_source"]) == 1 == len(record["sources"])
    assert record["units"]["by_source"][0]["units"] == record["units"]["count"]
    assert record["units"]["leaf_count"] >= len(seeded.leaves)
    assert [(p["path_id"], p["goal"], p["unit_ids"], p["active"]) for p in record["paths"]] == [
        (PATH_ID, "travel", seeded.leaves, True)
    ]


def test_unknown_subject_and_path_are_404(client: TestClient) -> None:
    seeded = seed_session(client)
    assert client.post("/api/v1/get_subject_record", json={"subject_id": "s-none"}).status_code == 404
    body = {"subject_id": seeded.subject_id, "path_id": "none"}
    assert client.post("/api/v1/get_learner_record", json=body).status_code == 404
    assert client.post("/api/v1/get_records_since", json=body | {"since": WEEK_START_LIMIT}).status_code == 404


def test_learner_record_has_each_part(client: TestClient) -> None:
    seeded = seed_session(client)
    today = _today(client, seeded)
    _answer(client, seeded, today, 10)
    record = _learner(client, seeded)
    assert set(record) == {"path", "inputs", "next_cursor", "progress", "review_states", "unit_states",
                           "study_time", "weak_points", "open_flags"}
    assert record["path"]["goal"] == "travel" and record["path"]["desired_retention"] == 0.9
    assert record["path"]["time_target"]["minutes"]["mon"] == 30
    assert len(record["inputs"]) == 1 and record["inputs"][0]["grades"]
    assert record["progress"]["parts"][0]["kind"] == "path"
    assert all(set(state) == {"unit_id", "due", "last_recall"} for state in record["unit_states"])
    assert len(record["study_time"]["days"]) == 28
    assert [(p["item_id"], p["wrong"]) for p in record["weak_points"]] == [(seeded.item_ids[2], 1)]
    assert record["open_flags"] == []
    assert all(0 <= state["retrievability"] <= 1 for state in record["review_states"])


def test_learner_record_pages_inputs(client: TestClient) -> None:
    seeded = seed_session(client)
    today = _today(client, seeded)
    for minute in range(10, 15):
        _answer(client, seeded, today, minute)
    seen: list[str] = []
    cursor: str | None = None
    pages = 0
    while True:
        record = _learner(client, seeded, limit=2, cursor=cursor)
        seen += [entry["input_id"] for entry in record["inputs"]]
        pages += 1
        cursor = record["next_cursor"]
        if cursor is None:
            break
    assert pages == 3 and len(seen) == 5 == len(set(seen))
    assert seen == [entry["input_id"] for entry in _learner(client, seeded)["inputs"]]


def test_records_since_excludes_older_rows(client: TestClient) -> None:
    seeded = seed_session(client)
    today = _today(client, seeded)
    _answer(client, seeded, today, 0, hour=8)
    _answer(client, seeded, today, 0, hour=10)
    result = _since(client, seeded, "2026-12-07T09:00:00-03:00")
    assert [entry["at"] for entry in result["inputs"]] == ["2026-12-07T10:00:00-03:00"]
    assert result["next_cursor"] is None


def test_since_without_offset_is_rejected(client: TestClient) -> None:
    seeded = seed_session(client)
    body = {"subject_id": seeded.subject_id, "path_id": PATH_ID, "since": "2026-12-01T09:00:00"}
    refused = client.post("/api/v1/get_records_since", json=body)
    assert refused.status_code == 422
    assert refused.json()["errors"][0]["field"] == "since"


def test_retired_item_appears_in_item_changes(client: TestClient) -> None:
    seeded = seed_session(client)
    target = seeded.item_ids[0]
    call(client, "retire_item", {"subject_id": seeded.subject_id, "item_id": target, "reason": "outdated"})
    changes = _since(client, seeded, WEEK_START_LIMIT)["item_changes"]
    assert [entry["item_id"] for entry in changes if entry["status"] == "retired"] == [target]


def test_flags_and_path_changes_come_on_the_first_page(client: TestClient) -> None:
    seeded = seed_session(client)
    flag_id = call(client, "flag_item", {"subject_id": seeded.subject_id, "item_id": seeded.item_ids[1],
                                         "reason": "typo"})["flag_id"]
    result = _since(client, seeded, WEEK_START_LIMIT)
    assert [entry["flag_id"] for entry in result["flags"]] == [flag_id]
    assert [entry["version"] for entry in result["path_changes"]] == [1]
    assert _learner(client, seeded)["open_flags"][0]["flag_id"] == flag_id
