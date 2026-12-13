import pytest
from fastapi.testclient import TestClient

from tests.integration.corpus_api import call
from tests.integration.item_seeds import PATH_ID
from tests.integration.rubric_seeds import BODY, RUBRIC, seed_rubric_item, submit_rubric

TAILSCALE = {"Tailscale-User-Login": "learner@example.org", "Tailscale-User-Name": "Learner"}
SOME_OVERLAP = {"layout": 1, "labels": 1}
CLEAR = {"layout": 2, "labels": 1}


def _queue(client: TestClient, subject_id: str) -> list[dict]:
    return call(client, "get_review_queue", {"subject_id": subject_id, "path_id": PATH_ID})["inputs"]


def _schedule(client: TestClient, subject_id: str, item_id: str) -> dict:
    return call(client, "get_item_schedule", {"subject_id": subject_id, "item_id": item_id})


def _grade(client: TestClient, subject_id: str, input_id: str, levels: dict, comment: str = "Good") -> object:
    return client.post("/api/v1/put_agent_grade", json={"subject_id": subject_id, "input_id": input_id, "levels": levels, "comment": comment})


def test_rubric_score_is_weighted_mean(client: TestClient) -> None:
    seeded, item_id = seed_rubric_item(client)
    result = submit_rubric(client, seeded.subject_id, item_id, SOME_OVERLAP)
    assert result["grade"]["grader"] == "self"
    assert result["grade"]["score"] == pytest.approx(2 / 3, abs=0.001)
    assert result["grade"]["rating"] == 2
    assert "layout: Some boxes overlap" in result["grade"]["feedback"]


def test_self_grade_updates_schedule_in_request(client: TestClient) -> None:
    seeded, item_id = seed_rubric_item(client)
    assert _schedule(client, seeded.subject_id, item_id)["reps"] == 0
    submit_rubric(client, seeded.subject_id, item_id, SOME_OVERLAP)
    assert _schedule(client, seeded.subject_id, item_id)["reps"] == 1


def test_queue_lists_only_without_agent_grade(client: TestClient) -> None:
    seeded, item_id = seed_rubric_item(client)
    first = submit_rubric(client, seeded.subject_id, item_id, SOME_OVERLAP)
    second = submit_rubric(client, seeded.subject_id, item_id, CLEAR, started_at="2026-12-15T09:10:00-03:00")
    queue = _queue(client, seeded.subject_id)
    assert [entry["input_id"] for entry in queue] == [first["input_id"], second["input_id"]]
    entry = queue[0]
    assert len(entry["files"]) == 1 and entry["files"][0]["media_type"] == "image/png"
    assert entry["rubric"] == RUBRIC and entry["content"]["levels"] == SOME_OVERLAP
    assert entry["self_grade"]["score"] == pytest.approx(2 / 3, abs=0.001)
    assert entry["self_grade"]["criteria"] == [
        {"criterion_id": "layout", "level": 1, "score": 0.5},
        {"criterion_id": "labels", "level": 1, "score": 1},
    ]
    assert _grade(client, seeded.subject_id, first["input_id"], CLEAR).status_code == 200
    assert [entry["input_id"] for entry in _queue(client, seeded.subject_id)] == [second["input_id"]]


def test_queue_pages_oldest_first(client: TestClient) -> None:
    seeded, item_id = seed_rubric_item(client)
    times = [f"2026-12-15T09:0{minute}:00-03:00" for minute in (3, 1, 2)]
    submitted = [submit_rubric(client, seeded.subject_id, item_id, CLEAR, started_at=at)["input_id"] for at in times]
    ids = [input_id for _, input_id in sorted(zip(times, submitted, strict=True))]
    body = {"subject_id": seeded.subject_id, "path_id": PATH_ID, "limit": 2}
    first = call(client, "get_review_queue", body)
    rest = call(client, "get_review_queue", {**body, "cursor": first["next_cursor"]})
    assert [entry["input_id"] for entry in first["inputs"]] == ids[:2]
    assert [entry["input_id"] for entry in rest["inputs"]] == ids[2:] and rest["next_cursor"] is None


def test_agent_grade_does_not_change_schedule(client: TestClient) -> None:
    seeded, item_id = seed_rubric_item(client)
    result = submit_rubric(client, seeded.subject_id, item_id, SOME_OVERLAP)
    before = _schedule(client, seeded.subject_id, item_id)
    graded = _grade(client, seeded.subject_id, result["input_id"], CLEAR, "Clear boxes.")
    assert graded.status_code == 200 and graded.json()["score"] == 1
    assert _schedule(client, seeded.subject_id, item_id) == before
    history = call(client, "get_input_history", {"subject_id": seeded.subject_id, "item_id": item_id})["inputs"][0]
    assert [(grade["grader"], grade["comment"]) for grade in history["grades"]] == [("self", None), ("agent", "Clear boxes.")]


def test_second_agent_grade_is_duplicate(client: TestClient) -> None:
    seeded, item_id = seed_rubric_item(client)
    result = submit_rubric(client, seeded.subject_id, item_id, SOME_OVERLAP)
    assert _grade(client, seeded.subject_id, result["input_id"], CLEAR).status_code == 200
    again = _grade(client, seeded.subject_id, result["input_id"], {"layout": 0, "labels": 0}, "x")
    assert again.status_code == 409 and again.json()["errors"][0]["code"] == "duplicate"


def test_level_outside_the_levels_is_refused(client: TestClient) -> None:
    seeded, item_id = seed_rubric_item(client)
    result = submit_rubric(client, seeded.subject_id, item_id, SOME_OVERLAP)
    response = _grade(client, seeded.subject_id, result["input_id"], {"layout": 3, "labels": 1})
    assert response.status_code == 422
    assert response.json()["errors"][0]["field"] == "levels.layout"


def test_unknown_input_is_refused(client: TestClient) -> None:
    seeded, _ = seed_rubric_item(client)
    response = _grade(client, seeded.subject_id, "in-missing", CLEAR)
    assert response.status_code == 404 and response.json()["errors"][0]["code"] == "unknown_input"


def test_input_without_rubric_is_refused(client: TestClient) -> None:
    seeded, _ = seed_rubric_item(client)
    card = seeded.item_ids[0]
    opened = call(client, "open_item", {"subject_id": seeded.subject_id, "item_id": card, "context": "practice", "device": "computer"})
    answered = call(client, "submit_input", {"subject_id": seeded.subject_id, "session_id": opened["session_id"], "item_id": card,
                                             "context": "practice", "content": {"rating": 3}, "started_at": "2026-12-15T09:00:05-03:00", "seconds": 3})
    response = _grade(client, seeded.subject_id, answered["input_id"], CLEAR)
    assert response.status_code == 422 and response.json()["errors"][0]["field"] == "input_id"


def test_agent_grade_through_private_network_is_refused(client: TestClient) -> None:
    seeded, item_id = seed_rubric_item(client)
    result = submit_rubric(client, seeded.subject_id, item_id, SOME_OVERLAP)
    body = {"subject_id": seeded.subject_id, "input_id": result["input_id"], "levels": CLEAR, "comment": "x"}
    response = client.post("/api/v1/put_agent_grade", json=body, headers=TAILSCALE)
    assert response.status_code == 403 and response.json()["errors"][0]["code"] == "private_network_write"


def test_session_item_carries_the_rubric_and_file_flags(client: TestClient) -> None:
    seeded, item_id = seed_rubric_item(client)
    opened = call(client, "open_item", {"subject_id": seeded.subject_id, "item_id": item_id, "context": "practice", "device": "computer"})
    item = opened["item"]
    assert (item["accepts_files"], item["host_submit"], item["rubric"]) == (True, False, RUBRIC)


@pytest.mark.parametrize(
    ("change", "field"),
    [
        ({"criteria": []}, "items[0].rubric.criteria"),
        ({"criteria": [{**RUBRIC["criteria"][0], "weight": 0}]}, "items[0].rubric.criteria[0].weight"),
        ({"criteria": [{**RUBRIC["criteria"][0], "levels": RUBRIC["criteria"][0]["levels"][:1]}]}, "items[0].rubric.criteria[0].levels"),
        ({"criteria": [{**RUBRIC["criteria"][0], "levels": RUBRIC["criteria"][0]["levels"][::-1]}]}, "items[0].rubric.criteria[0]"),
    ],
)
def test_bad_rubric_is_refused_by_add_items(client: TestClient, change: dict, field: str) -> None:
    seeded, _ = seed_rubric_item(client)
    item = {"type": "rubric-task@1", "unit_id": seeded.leaves[0], "body": BODY, "answer": {}, "rubric": change,
            "citations": [{"passage_id": seeded.passages[0], "quote": "En un lugar de la Mancha"}]}
    response = client.post("/api/v1/add_items", json={"subject_id": seeded.subject_id, "path_id": PATH_ID, "items": [item]})
    assert response.status_code == 422
    assert field in {entry["field"] for entry in response.json()["errors"]}


def test_rubric_task_without_rubric_is_refused(client: TestClient) -> None:
    seeded, _ = seed_rubric_item(client)
    item = {"type": "rubric-task@1", "unit_id": seeded.leaves[0], "body": BODY, "answer": {},
            "citations": [{"passage_id": seeded.passages[0], "quote": "En un lugar de la Mancha"}]}
    response = client.post("/api/v1/add_items", json={"subject_id": seeded.subject_id, "path_id": PATH_ID, "items": [item]})
    assert response.status_code == 422 and response.json()["errors"][0]["field"] == "items[0].rubric"
