import sqlite3
from datetime import date

from fastapi.testclient import TestClient

from organon.store.db import open_subject
from tests.integration.corpus_api import call
from tests.integration.item_seeds import PATH_ID
from tests.integration.session_seeds import SESSION_NOW, seed_session


def _submit_review(client: TestClient, subject_id: str, item_id: str, at: str) -> None:
    today = call(client, "get_today", {"subject_id": subject_id, "device": "computer"})
    call(client, "submit_input", {"subject_id": subject_id, "session_id": today["session_id"], "item_id": item_id,
                                  "context": "review", "content": {"rating": 3}, "started_at": at, "seconds": 6})


def _due(client: TestClient, subject_id: str, now: str) -> list[str]:
    call(client, "_test/clock", {"now": now})
    return [u["unit_id"] for u in call(client, "list_due_recalls", {"subject_id": subject_id, "path_id": PATH_ID})["units"]]


def _start(client: TestClient, subject_id: str, unit_id: str, mode: str = "written") -> dict:
    return call(client, "start_recall", {"subject_id": subject_id, "path_id": PATH_ID, "unit_id": unit_id, "mode": mode})


def _finish(client: TestClient, subject_id: str, recall: dict, marked: list[int]) -> dict:
    return call(client, "finish_recall", {"subject_id": subject_id, "recall_id": recall["recall_id"],
                                          "marked": marked, "text": "t", "seconds": 30})


def test_finish_stores_score_and_schedules_unit(client: TestClient) -> None:
    seeded = seed_session(client)
    recall = _start(client, seeded.subject_id, seeded.leaves[0])
    count = len(recall["idea_units"])
    assert count >= 1 and recall["idea_source"] == "passages"
    marked = list(range(count))
    done = _finish(client, seeded.subject_id, recall, marked)
    assert (done["score"], done["rating"], done["marked_count"]) == (1.0, 4, count)
    history = call(client, "get_input_history", {"subject_id": seeded.subject_id, "unit_id": seeded.leaves[0]})
    recalls = [i for i in history["inputs"] if i["kind"] == "recall"]
    assert len(recalls) == 1 and recalls[0]["grades"][0]["grader"] == "self" and recalls[0]["context"] == "review"
    assert done["next_due"] > SESSION_NOW
    again = client.post("/api/v1/finish_recall", json={"subject_id": seeded.subject_id,
                                                        "recall_id": recall["recall_id"], "marked": [], "seconds": 1})
    assert again.status_code == 409 and again.json()["errors"][0]["code"] == "recall_finished"


def test_duplicate_and_unknown_index(client: TestClient) -> None:
    seeded = seed_session(client)
    recall = _start(client, seeded.subject_id, seeded.leaves[0])
    base = {"subject_id": seeded.subject_id, "recall_id": recall["recall_id"], "seconds": 1}
    duplicate = client.post("/api/v1/finish_recall", json=base | {"marked": [0, 0]})
    assert duplicate.status_code == 422 and duplicate.json()["errors"][0]["code"] == "duplicate_index"
    unknown = client.post("/api/v1/finish_recall", json=base | {"marked": [999]})
    assert unknown.status_code == 422


def test_first_due_next_day(client: TestClient) -> None:
    seeded = seed_session(client)
    _submit_review(client, seeded.subject_id, seeded.item_ids[0], "2026-12-07T08:05:00-03:00")
    assert seeded.leaves[0] not in _due(client, seeded.subject_id, "2026-12-07T08:10:00-03:00")
    assert seeded.leaves[0] in _due(client, seeded.subject_id, "2026-12-08T08:00:00-03:00")


def test_deadline_caps_unit_interval(client: TestClient) -> None:
    seeded = seed_session(client)
    call(client, "update_path_settings", {"subject_id": seeded.subject_id, "path_id": PATH_ID, "deadline": "2026-12-10"})
    recall = _start(client, seeded.subject_id, seeded.leaves[0])
    done = _finish(client, seeded.subject_id, recall, list(range(len(recall["idea_units"]))))
    assert date.fromisoformat(done["next_due"][:10]) <= date(2026, 12, 10)


def test_existing_subject_gets_no_unit_rows_before_opt_in(client: TestClient) -> None:
    seeded = seed_session(client)
    conn = open_subject(client.app.state.context.settings.home, seeded.subject_id)
    conn.execute("UPDATE param SET value_json = 'false' WHERE key = 'unit_recall.enabled'")
    conn.commit()
    conn.close()
    _submit_review(client, seeded.subject_id, seeded.item_ids[0], "2026-12-07T08:05:00-03:00")
    recall = _start(client, seeded.subject_id, seeded.leaves[0])
    assert _finish(client, seeded.subject_id, recall, [0])["next_due"] is None
    assert _due(client, seeded.subject_id, "2026-12-30T08:00:00-03:00") == []
    conn = sqlite3.connect(client.app.state.context.settings.home / "subjects" / seeded.subject_id / "subject.sqlite")
    assert conn.execute("SELECT count(*) FROM unit_schedule").fetchone()[0] == 0
    conn.close()


def test_start_unit_recall_needs_web_origin_and_runs_once(client: TestClient) -> None:
    seeded = seed_session(client)
    body = {"subject_id": seeded.subject_id}
    assert call(client, "get_unit_recall_state", body)["enabled"] is True
    port = client.app.state.context.settings.port
    again = client.post("/api/v1/start_unit_recall", json=body, headers={"origin": f"http://127.0.0.1:{port}"})
    assert again.status_code == 409 and again.json()["errors"][0]["code"] == "already_started"
    assert client.post("/api/v1/start_unit_recall", json=body).status_code == 403


def test_legacy_subject_opt_in_seeds_units(settings, tmp_path) -> None:
    from organon.api.app import create_app
    from tests.integration.test_legacy_subject import build_fixture, register

    db_path = build_fixture(tmp_path / "legacy.sqlite")
    conn = sqlite3.connect(db_path)
    conn.executemany("INSERT INTO topico_secao(topico, secao, origem, score) VALUES (?, ?, 'titulo', 1)",
                     [(10, 1), (10, 2), (20, 3)])
    conn.executemany("INSERT INTO giro_evento(topico, data, recall) VALUES (?, ?, ?)",
                     [(10, "2026-11-01", 0.6), (10, "2026-11-08", 0.85), (20, "2026-11-02", 70), (20, "2026-11-20", 95)])
    conn.commit()
    conn.close()
    with TestClient(create_app(settings)) as client:
        register(client, db_path)
        body = {"subject_id": "pscpp"}
        assert call(client, "get_unit_recall_state", body) == {"enabled": False, "started_at": None, "legacy": True}
        assert client.post("/api/v1/start_unit_recall", json=body).status_code == 403
        origin = {"origin": f"http://127.0.0.1:{settings.port}"}
        started = client.post("/api/v1/start_unit_recall", json=body, headers=origin)
        assert started.status_code == 200 and started.json()["seeded_units"] == 3
        assert call(client, "get_unit_recall_state", body)["enabled"] is True
        assert client.post("/api/v1/start_unit_recall", json=body, headers=origin).status_code == 409
