from fastapi.testclient import TestClient

from corpus_api import add_markdown, call, new_subject, outline_leaves, wait_job
from organon.settings import Settings
from organon.store.db import open_subject


def test_edit_survives_reingest(client: TestClient, test_settings: Settings) -> None:
    subject_id = new_subject(client)
    source_id, job = add_markdown(client, subject_id)
    assert job["state"] == "done", job
    first, second, third = (leaf["unit_id"] for leaf in outline_leaves(client, subject_id, source_id)[:3])
    renamed = call(client, "edit_structure", {
        "subject_id": subject_id, "op": "rename", "args": {"unit_id": first, "title": "Hidalgo"}, "reason": "shorter title",
    })
    assert renamed["new_unit_ids"] == [first]
    merged = call(client, "edit_structure", {
        "subject_id": subject_id, "op": "merge", "args": {"unit_ids": [second, third], "title": "Rocinante y Dulcinea"},
        "reason": "one study session",
    })
    new_id = merged["new_unit_ids"][0]
    assert sorted(entry["old_id"] for entry in merged["map"]) == sorted([second, third])
    assert {entry["new_ids"][0] for entry in merged["map"]} == {new_id}
    before = outline_leaves(client, subject_id, source_id)
    job_id = call(client, "reingest_source", {"subject_id": subject_id, "source_id": source_id})["job_id"]
    assert wait_job(client, job_id)["state"] == "done"
    after = outline_leaves(client, subject_id, source_id)
    assert [(leaf["unit_id"], leaf["title"]) for leaf in after] == [(leaf["unit_id"], leaf["title"]) for leaf in before]
    assert (after[0]["unit_id"], after[0]["title"]) == (first, "Hidalgo")
    assert (after[1]["unit_id"], after[1]["title"]) == (new_id, "Rocinante y Dulcinea")
    assert not {second, third} & {leaf["unit_id"] for leaf in after}
    report = call(client, "get_ingest_report", {"subject_id": subject_id, "source_id": source_id})
    assert [w["code"] for w in report["warnings"]] == []
    conn = open_subject(test_settings.home, subject_id)
    try:
        reasons = [row["reason"] for row in conn.execute("SELECT reason FROM unit_edit ORDER BY at")]
        retired = {row["id"] for row in conn.execute("SELECT id FROM unit WHERE retired_at IS NOT NULL")}
    finally:
        conn.close()
    assert reasons == ["shorter title", "one study session"]
    assert {second, third} <= retired
