from fastapi.testclient import TestClient

from corpus_api import add_markdown, call, new_subject, wait_job
from organon.corpus.embedding import EMBEDDING_MODEL
from organon.settings import Settings
from organon.store.db import open_subject

OLD_MODEL = "old/model"


def stored_models(settings: Settings, subject_id: str) -> set[str]:
    conn = open_subject(settings.home, subject_id)
    try:
        return {row["model"] for row in conn.execute("SELECT model FROM passage_vector")}
    finally:
        conn.close()


def test_changed_model_rebuilds_vectors(client: TestClient, test_settings: Settings) -> None:
    subject_id = new_subject(client)
    _, job = add_markdown(client, subject_id)
    assert job["state"] == "done", job
    call(client, "_test/run_jobs", {})
    conn = open_subject(test_settings.home, subject_id)
    conn.execute("UPDATE passage_vector SET model = ?", (OLD_MODEL,))
    conn.commit()
    conn.close()
    assert stored_models(test_settings, subject_id) == {OLD_MODEL}
    rebuilt = wait_job(client, call(client, "rebuild_index", {"subject_id": subject_id})["job_id"])
    assert rebuilt["state"] == "done", rebuilt
    assert rebuilt["result"]["vectors"] > 0
    assert stored_models(test_settings, subject_id) == {EMBEDDING_MODEL}
