from typing import Any

from tests.e2e.study_seed import Study
from tests.integration.item_seeds import PATH_ID
from tests.integration.rubric_seeds import BODY, PNG, RUBRIC, STARTED_AT

QUOTE = "En un lugar de la Mancha"


def add_rubric_item(study: Study) -> str:
    seeded = study.seeded
    study.call("enable_plugin", {"subject_id": seeded.subject_id, "path_id": PATH_ID, "plugin_id": "rubric-task", "major": 1})
    item = {
        "type": "rubric-task@1",
        "unit_id": seeded.leaves[0],
        "body": BODY,
        "answer": {},
        "rubric": RUBRIC,
        "citations": [{"passage_id": seeded.passages[0], "quote": QUOTE}],
    }
    return study.call("add_items", {"subject_id": seeded.subject_id, "path_id": PATH_ID, "items": [item]})["item_ids"][0]


def submit_through_api(study: Study, item_id: str, levels: dict[str, int], started_at: str = STARTED_AT) -> str:
    subject_id = study.seeded.subject_id
    uploaded = study.client.post(
        "/api/v1/upload_input_file",
        data={"subject_id": subject_id, "item_id": item_id},
        files={"file": (PNG.name, PNG.read_bytes(), "image/png")},
    )
    assert uploaded.status_code == 200, uploaded.text
    opened = study.call("open_item", {"subject_id": subject_id, "item_id": item_id, "context": "practice", "device": "computer"})
    body: dict[str, Any] = {
        "subject_id": subject_id,
        "session_id": opened["session_id"],
        "item_id": item_id,
        "context": "practice",
        "content": {"levels": levels, "files": [uploaded.json()["file_id"]]},
        "started_at": started_at,
        "seconds": 20,
    }
    return study.call("submit_input", body)["input_id"]
