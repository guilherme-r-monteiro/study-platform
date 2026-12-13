from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from organon.store.db import open_subject
from tests.integration.corpus_api import call
from tests.integration.item_seeds import PATH_ID
from tests.integration.session_seeds import seed_path_items

NOW = "2026-12-01T07:00:00-03:00"


def _roadmap(client: TestClient) -> tuple[str, dict[str, Any]]:
    seeded = seed_path_items(client)
    call(client, "_test/clock", {"now": NOW})
    return seeded.subject_id, call(client, "get_roadmap", {"subject_id": seeded.subject_id, "path_id": PATH_ID})


def _plan_rows(home: Path, subject_id: str) -> int:
    conn = open_subject(home, subject_id)
    try:
        return int(conn.execute("SELECT count(*) FROM plan_day WHERE path_id = ?", (PATH_ID,)).fetchone()[0])
    finally:
        conn.close()


def test_roadmap_has_14_days_and_writes_plan_rows(client: TestClient, home: Path) -> None:
    subject_id, roadmap = _roadmap(client)
    assert len(roadmap["days"]) == 14
    assert roadmap["days"][0]["day"] == "2026-12-01"
    tasks = [task for day in roadmap["days"] for task in day["tasks"]]
    assert tasks
    assert _plan_rows(home, subject_id) == len(tasks)
    assert 0.80 <= roadmap["retention"] <= 0.95


def test_no_deadline_gives_null(client: TestClient) -> None:
    _subject_id, roadmap = _roadmap(client)
    assert roadmap["deadline"] is None
    assert roadmap["param_note"] is None


def test_same_records_same_plan(client: TestClient, home: Path) -> None:
    subject_id, first = _roadmap(client)
    second = call(client, "get_roadmap", {"subject_id": subject_id, "path_id": PATH_ID})
    assert second["days"] == first["days"]
    assert second["deadline"] == first["deadline"]
    assert _plan_rows(home, subject_id) == sum(len(day["tasks"]) for day in second["days"])


def test_unknown_path_gives_404(client: TestClient) -> None:
    subject_id, _roadmap_out = _roadmap(client)
    response = client.post("/api/v1/get_roadmap", json={"subject_id": subject_id, "path_id": "missing"})
    assert response.status_code == 404
    assert response.json()["errors"][0]["code"] == "unknown_path"
