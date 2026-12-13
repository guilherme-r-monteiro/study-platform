import sqlite3
from fastapi.testclient import TestClient

from organon.engine.pretest import new_units, pretest_entries
from organon.settings import Settings
from organon.store.db import open_subject
from tests.integration.corpus_api import call
from tests.integration.session_seeds import seed_session
from tests.unit.study_seed import PATH_ID, add_answer, add_item

STARTED_AT = "2026-12-07T08:20:00-03:00"
SCHEDULE_ROWS = "SELECT item_id, fsrs_json, due, reps FROM item_schedule ORDER BY item_id"


def test_new_unit_items_are_pretest_entries(study_conn: sqlite3.Connection) -> None:
    add_item(study_conn, "i1", "u1")
    add_item(study_conn, "i2", "u1")
    add_item(study_conn, "i3", "u1", status="retired")
    entries = pretest_entries(study_conn, PATH_ID, new_units(study_conn, PATH_ID))
    assert [(entry.item_id, entry.context) for entry in entries] == [("i1", "pretest"), ("i2", "pretest")]


def test_unit_with_review_input_is_not_new(study_conn: sqlite3.Connection) -> None:
    add_item(study_conn, "i1", "u1")
    add_item(study_conn, "i2", "u2")
    add_answer(study_conn, "in1", "i1", "u1", "review", 3)
    assert new_units(study_conn, PATH_ID) == ["u2"]
    assert [e.item_id for e in pretest_entries(study_conn, PATH_ID, new_units(study_conn, PATH_ID))] == ["i2"]


def test_pretest_input_alone_keeps_unit_new(study_conn: sqlite3.Connection) -> None:
    add_item(study_conn, "i1", "u1")
    add_answer(study_conn, "in1", "i1", "u1", "pretest", 1)
    assert new_units(study_conn, PATH_ID) == ["u1", "u2"]


def test_pretest_input_keeps_schedule(client: TestClient, test_settings: Settings) -> None:
    seeded = seed_session(client)
    today = call(client, "get_today", {"subject_id": seeded.subject_id, "device": "computer"})
    assert {entry["item_id"] for entry in today["pretest"]} == set(seeded.item_ids)
    assert all(entry["context"] == "pretest" for entry in today["pretest"])
    assert all(entry["context"] != "pretest" for entry in today["items"])
    first = seeded.item_ids[0]
    review = {"subject_id": seeded.subject_id, "session_id": today["session_id"], "item_id": first,
              "content": {"rating": 3}, "started_at": STARTED_AT, "seconds": 5}
    call(client, "submit_input", review | {"context": "review"})
    before = _schedule(test_settings, seeded.subject_id)
    second = seeded.item_ids[4]
    answered = call(client, "submit_input", review | {"item_id": second, "context": "pretest", "content": {"rating": 1}})
    assert answered["grade"]["rating"] == 1 and answered["next_item"]["context"] != "pretest"
    assert _schedule(test_settings, seeded.subject_id) == before


def _schedule(settings: Settings, subject_id: str) -> list[tuple[object, ...]]:
    conn = open_subject(settings.home, subject_id)
    try:
        return [tuple(row) for row in conn.execute(SCHEDULE_ROWS)]
    finally:
        conn.close()
