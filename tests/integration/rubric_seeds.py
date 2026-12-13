import hashlib
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from tests.integration.corpus_api import call
from tests.integration.item_seeds import PATH_ID
from tests.integration.session_seeds import QUOTE_PLACE, Seeded, seed_path_items

CORPUS = Path(__file__).resolve().parents[1] / "fixtures" / "corpus"
PNG = CORPUS / "drawing.png"
NOW = "2026-12-15T09:00:00-03:00"
STARTED_AT = "2026-12-15T09:00:05-03:00"
RUBRIC = {
    "criteria": [
        {"id": "layout", "title": "Layout", "weight": 2, "levels": [
            {"score": 0, "description": "Boxes overlap"},
            {"score": 0.5, "description": "Some boxes overlap"},
            {"score": 1, "description": "Clear layout"}]},
        {"id": "labels", "title": "Labels", "weight": 1, "levels": [
            {"score": 0, "description": "No labels"},
            {"score": 1, "description": "Each box has a label"}]},
    ]
}
BODY = {
    "prompt": "Draw the places of the first paragraph as boxes with arrows, then take a photo.",
    "accepts": ["photo", "drawing", "file", "video", "audio", "midi"],
    "reference": {"markdown": "Three boxes: **la Mancha**, the house, the hidalgo.", "media": None},
}


def seed_rubric_item(client: TestClient) -> tuple[Seeded, str]:
    seeded = seed_path_items(client)
    call(client, "_test/clock", {"now": NOW})
    path = {"subject_id": seeded.subject_id, "path_id": PATH_ID}
    call(client, "enable_plugin", {**path, "plugin_id": "rubric-task", "major": 1})
    item = {
        "type": "rubric-task@1",
        "unit_id": seeded.leaves[0],
        "body": BODY,
        "answer": {},
        "rubric": RUBRIC,
        "citations": [{"passage_id": seeded.passages[0], "quote": QUOTE_PLACE}],
    }
    return seeded, call(client, "add_items", {**path, "items": [item]})["item_ids"][0]


def upload(client: TestClient, subject_id: str, item_id: str, path: Path = PNG, media_type: str = "image/png") -> Any:
    return client.post(
        "/api/v1/upload_input_file",
        data={"subject_id": subject_id, "item_id": item_id},
        files={"file": (path.name, path.read_bytes(), media_type)},
    )


def uploaded_id(client: TestClient, subject_id: str, item_id: str) -> str:
    response = upload(client, subject_id, item_id)
    assert response.status_code == 200, response.text
    return response.json()["file_id"]


def open_session(client: TestClient, subject_id: str, item_id: str, context: str = "practice") -> str:
    opened = call(client, "open_item", {"subject_id": subject_id, "item_id": item_id, "context": context, "device": "computer"})
    return opened["session_id"]


def submit(
    client: TestClient, subject_id: str, session_id: str, item_id: str, content: dict[str, Any],
    context: str = "practice", started_at: str = STARTED_AT,
) -> Any:
    body = {"subject_id": subject_id, "session_id": session_id, "item_id": item_id, "context": context,
            "content": content, "started_at": started_at, "seconds": 30}
    return client.post("/api/v1/submit_input", json=body)


def submit_rubric(
    client: TestClient, subject_id: str, item_id: str, levels: dict[str, int],
    context: str = "practice", started_at: str = STARTED_AT,
) -> dict[str, Any]:
    file_id = uploaded_id(client, subject_id, item_id)
    session_id = open_session(client, subject_id, item_id, context)
    response = submit(client, subject_id, session_id, item_id, {"levels": levels, "files": [file_id]}, context, started_at)
    assert response.status_code == 200, response.text
    return response.json()


def sha256_of(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()
