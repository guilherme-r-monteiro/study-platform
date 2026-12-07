import time
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

QUIJOTE = Path(__file__).resolve().parents[1] / "fixtures" / "corpus" / "es-quijote.md"
WAIT_S = 60.0
POLL_S = 0.05
TERMINAL = ("done", "failed")

def call(client: TestClient, op: str, body: dict[str, Any]) -> Any:
    response = client.post(f"/api/v1/{op}", json=body)
    assert response.status_code == 200, response.text
    return response.json()

def wait_job(client: TestClient, job_id: str) -> dict[str, Any]:
    deadline = time.monotonic() + WAIT_S
    job = call(client, "get_job", {"job_id": job_id})
    while job["state"] not in TERMINAL and time.monotonic() < deadline:
        time.sleep(POLL_S)
        job = call(client, "get_job", {"job_id": job_id})
    return job

def new_subject(client: TestClient, leaf_min_words: int = 50) -> str:
    subject_id = call(client, "create_subject", {"title": "Spanish", "language": "es"})["subject_id"]
    call(client, "update_corpus_params", {"subject_id": subject_id, "leaf_min_words": leaf_min_words})
    return subject_id

def add_markdown(client: TestClient, subject_id: str, path: Path = QUIJOTE, **fields: Any) -> tuple[str, dict[str, Any]]:
    body = {"subject_id": subject_id, "file_path": str(path), "type": "text", "language": "es", "title": "Quijote", **fields}
    answer = call(client, "add_source", body)
    return answer["source_id"], wait_job(client, answer["job_id"])

def leaves(outline: dict[str, Any]) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    for unit in outline["units"]:
        found.extend(_leaves_of(unit))
    return found

def _leaves_of(unit: dict[str, Any]) -> list[dict[str, Any]]:
    if unit["is_leaf"]:
        return [unit]
    return [leaf for child in unit["children"] for leaf in _leaves_of(child)]

def outline_leaves(client: TestClient, subject_id: str, source_id: str) -> list[dict[str, Any]]:
    return leaves(call(client, "get_outline", {"subject_id": subject_id, "source_id": source_id}))
