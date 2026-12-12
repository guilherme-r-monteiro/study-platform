import sqlite3
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from organon.store.db import open_subject
from tests.integration.corpus_api import call
from tests.integration.item_seeds import PATH_ID, seeded_path

DAY_START = "2026-12-01T19:00:00-03:00"
OTHER_DAY = "2026-12-02T19:00:00-03:00"


def _active(client: TestClient) -> str:
    subject_id, _units, _items = seeded_path(client)
    call(client, "set_active_path", {"subject_id": subject_id, "path_id": PATH_ID})
    return subject_id


def _beat(client: TestClient, subject_id: str, at: str, **fields: Any) -> dict[str, Any]:
    call(client, "_test/clock", {"now": at})
    return call(client, "post_activity", {"subject_id": subject_id, "kind": "input", **fields})


def _sessions(home: Path, subject_id: str) -> list[sqlite3.Row]:
    conn = open_subject(home, subject_id)
    try:
        return conn.execute("SELECT * FROM session WHERE prepared_id IS NULL").fetchall()
    finally:
        conn.close()


def _details(client: TestClient, subject_id: str, start: str, end: str) -> list[dict[str, Any]]:
    body = {"subject_id": subject_id, "path_id": PATH_ID, "from": start, "to": end}
    return call(client, "get_time_details", body)["days"]


def test_free_session_made_without_session_id(client: TestClient, home: Path) -> None:
    subject_id = _active(client)
    assert _beat(client, subject_id, DAY_START) == {"accepted": True}
    _beat(client, subject_id, "2026-12-01T19:00:30-03:00")
    assert len(_sessions(home, subject_id)) == 1
    _beat(client, subject_id, OTHER_DAY)
    assert len(_sessions(home, subject_id)) == 2


def test_unknown_session_gives_404(client: TestClient) -> None:
    subject_id = _active(client)
    call(client, "_test/clock", {"now": DAY_START})
    response = client.post("/api/v1/post_activity", json={"subject_id": subject_id, "session_id": "s-none", "kind": "scroll"})
    assert response.status_code == 404
    assert response.json()["errors"][0]["code"] == "unknown_session"


def test_details_one_entry_per_day(client: TestClient) -> None:
    subject_id = _active(client)
    days = _details(client, subject_id, "2026-12-01", "2026-12-14")
    assert len(days) == 14
    assert {day["target_minutes"] for day in days} == {30}
    assert {day["actual_minutes"] for day in days} == {0.0}


def test_details_sum_active_minutes_and_skip_idle_gap(client: TestClient) -> None:
    subject_id = _active(client)
    for at in ("19:00:00", "19:00:30", "19:01:00", "19:06:00", "19:06:30"):
        _beat(client, subject_id, f"2026-12-01T{at}-03:00")
    days = _details(client, subject_id, "2026-12-01", "2026-12-02")
    assert [day["actual_minutes"] for day in days] == [1.5, 0.0]


def test_details_reject_a_period_over_366_days(client: TestClient) -> None:
    subject_id = _active(client)
    body = {"subject_id": subject_id, "path_id": PATH_ID, "from": "2026-01-01", "to": "2027-01-02"}
    assert client.post("/api/v1/get_time_details", json=body).status_code == 422
