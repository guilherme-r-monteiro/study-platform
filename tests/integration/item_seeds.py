from typing import Any

from fastapi.testclient import TestClient

from tests.integration.corpus_api import add_markdown, call, new_subject, outline_leaves

PATH_ID = "spanish-travel"
QUOTE = "En un lugar de la Mancha"
WEEK = {day: 30 for day in ("mon", "tue", "wed", "thu", "fri", "sat", "sun")}


def put_path(client: TestClient, subject_id: str, units: list[str]) -> int:
    document = {
        "schema_version": 1,
        "id": PATH_ID,
        "title": "Spanish",
        "goal": "travel",
        "time_target": {"valid_from": "2026-12-01", "minutes": WEEK},
        "units": units,
    }
    return call(client, "put_path", {"subject_id": subject_id, "document": document})["version"]


def flashcard(client: TestClient, subject_id: str, unit_id: str) -> dict[str, Any]:
    unit = call(client, "get_unit", {"subject_id": subject_id, "unit_id": unit_id, "format": "passages"})
    passage = unit["passages"][0]
    return {
        "type": "flashcard@1",
        "unit_id": unit_id,
        "body": {"front": "A"},
        "answer": {"back": "B"},
        "citations": [{"passage_id": passage["passage_id"], "quote": passage["text"][:30]}],
    }


def seeded_path(client: TestClient) -> tuple[str, list[str], list[str]]:
    subject_id = new_subject(client)
    source_id, job = add_markdown(client, subject_id)
    assert job["state"] == "done", job
    units = [leaf["unit_id"] for leaf in outline_leaves(client, subject_id, source_id)][:2]
    put_path(client, subject_id, units)
    items = [flashcard(client, subject_id, unit_id) for unit_id in units]
    added = call(client, "add_items", {"subject_id": subject_id, "path_id": PATH_ID, "items": items})
    return subject_id, units, added["item_ids"]
