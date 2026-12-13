from typing import Any

from fastapi.testclient import TestClient

from organon.store.paths import path_database
from organon.settings import Settings
from tests.integration.corpus_api import call
from tests.integration.item_seeds import PATH_ID
from tests.integration.session_seeds import QUOTE_PLACE, Seeded, seed_path_items

METRICS = [
    {"name": "speed", "label": "Velocidad", "unit": "wpm", "target": 120, "direction": "higher"},
    {"name": "errors", "label": "Errores", "unit": "count", "target": 2, "direction": "lower"},
]
BODY = {"instructions": "Lea en voz alta.\n\nCuente las palabras.", "minutes": 10, "metrics": METRICS}
DAYS = ["2026-12-07T19:00:00-03:00", "2026-12-14T19:00:00-03:00", "2026-12-21T19:00:00-03:00"]


def _seed_task(client: TestClient) -> tuple[Seeded, str]:
    seeded = seed_path_items(client)
    item = {
        "type": "practice-task@1",
        "unit_id": seeded.leaves[0],
        "body": BODY,
        "answer": {},
        "citations": [{"passage_id": seeded.passages[0], "quote": QUOTE_PLACE}],
    }
    added = call(client, "add_items", {"subject_id": seeded.subject_id, "path_id": PATH_ID, "items": [item]})
    return seeded, added["item_ids"][0]


def _start(client: TestClient, seeded: Seeded, task: str, now: str) -> str:
    call(client, "_test/clock", {"now": now})
    started = call(client, "start_practice", {"subject_id": seeded.subject_id, "path_id": PATH_ID, "item_id": task})
    assert started["item"]["context"] == "practice"
    return started["session_id"]


def _body(seeded: Seeded, session_id: str, task: str, now: str, values: dict[str, Any]) -> dict[str, Any]:
    return {
        "subject_id": seeded.subject_id,
        "session_id": session_id,
        "item_id": task,
        "context": "practice",
        "content": {"values": values},
        "started_at": now,
        "seconds": 600,
    }


def _practice_day(client: TestClient, seeded: Seeded, task: str, now: str, speed: float, errors: float) -> dict[str, Any]:
    session_id = _start(client, seeded, task, now)
    return call(client, "submit_input", _body(seeded, session_id, task, now, {"speed": speed, "errors": errors}))


def _three_days(client: TestClient, seeded: Seeded, task: str) -> None:
    for now, speed, errors in zip(DAYS, [95, 110, 125], [6, 3, 2], strict=True):
        _practice_day(client, seeded, task, now, speed, errors)


def test_values_stored_per_metric(client: TestClient, test_settings: Settings) -> None:
    seeded, task = _seed_task(client)
    result = _practice_day(client, seeded, task, DAYS[0], 130, 1)
    assert result["grade"]["score"] == 1.0
    assert "Velocidad: 130 wpm (target 120 wpm) ✔" in result["grade"]["feedback"]
    with path_database(test_settings.home, seeded.subject_id) as conn:
        rows = conn.execute("SELECT metric, value, unit FROM metric_value WHERE input_id = ? ORDER BY metric", (result["input_id"],)).fetchall()
    assert [(row["metric"], row["value"], row["unit"]) for row in rows] == [("errors", 1.0, "count"), ("speed", 130.0, "wpm")]


def test_practice_does_not_change_schedule(client: TestClient) -> None:
    seeded, task = _seed_task(client)
    _practice_day(client, seeded, task, DAYS[0], 130, 1)
    schedule = call(client, "get_item_schedule", {"subject_id": seeded.subject_id, "item_id": task})
    assert (schedule["due"], schedule["reps"], schedule["last_review"]) == (None, 0, None)


def test_series_in_time_order(client: TestClient) -> None:
    seeded, task = _seed_task(client)
    for now, speed, errors in reversed(list(zip(DAYS, [95, 110, 125], [6, 3, 2], strict=True))):
        _practice_day(client, seeded, task, now, speed, errors)
    series = call(client, "get_metric_series", {"subject_id": seeded.subject_id, "item_id": task})["metrics"]
    by_name = {metric["name"]: metric for metric in series}
    assert [point["value"] for point in by_name["speed"]["points"]] == [95, 110, 125]
    assert [point["value"] for point in by_name["errors"]["points"]] == [6, 3, 2]
    assert by_name["errors"]["target"] == 2
    assert by_name["speed"]["unit"] == "wpm"
    assert [point["at"] for point in by_name["speed"]["points"]] == sorted(point["at"] for point in by_name["speed"]["points"])


def test_practice_not_in_weekly_score(client: TestClient) -> None:
    seeded, task = _seed_task(client)
    _three_days(client, seeded, task)
    parts = call(client, "get_progress", {"subject_id": seeded.subject_id, "path_id": PATH_ID})["parts"]
    assert [week["answered"] for part in parts for week in part["weeks"]] == []


def test_missing_metric_rejected(client: TestClient) -> None:
    seeded, task = _seed_task(client)
    session_id = _start(client, seeded, task, DAYS[0])
    response = client.post("/api/v1/submit_input", json=_body(seeded, session_id, task, DAYS[0], {"speed": 130}))
    assert response.status_code == 422
    assert response.json()["errors"][0]["field"] == "content.values.errors"


def test_practice_task_is_not_in_today(client: TestClient) -> None:
    seeded, task = _seed_task(client)
    call(client, "_test/clock", {"now": DAYS[0]})
    today = call(client, "get_today", {"subject_id": seeded.subject_id, "device": "computer"})
    assert task not in [item["item_id"] for item in today["items"] + today["pretest"]]


def test_list_practice_tasks_shows_last_session(client: TestClient) -> None:
    seeded, task = _seed_task(client)
    ids = {"subject_id": seeded.subject_id, "path_id": PATH_ID}
    listed = call(client, "list_practice_tasks", ids)["tasks"]
    assert [(entry["item_id"], entry["title"], entry["minutes"], entry["last_at"]) for entry in listed] == [(task, "Lea en voz alta.", 10, None)]
    assert [metric["name"] for metric in listed[0]["metrics"]] == ["speed", "errors"]
    _practice_day(client, seeded, task, DAYS[0], 130, 1)
    assert call(client, "list_practice_tasks", ids)["tasks"][0]["last_at"] == DAYS[0]


def test_start_practice_rejects_other_item_types(client: TestClient) -> None:
    seeded, _ = _seed_task(client)
    response = client.post("/api/v1/start_practice", json={"subject_id": seeded.subject_id, "path_id": PATH_ID, "item_id": seeded.item_ids[0]})
    assert response.status_code == 422
