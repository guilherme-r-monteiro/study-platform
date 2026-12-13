import json
import sqlite3
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from organon.kit.report import CheckStatus
from organon.kit.runner import run_checks
from organon.plugins.files import BUILTIN_PLUGINS_DIR
from organon.settings import Settings
from organon.store.db import database_path
from tests.integration.corpus_api import call
from tests.integration.item_seeds import PATH_ID
from tests.integration.session_seeds import QUOTE_PLACE, QUOTE_TIME, Seeded, seed_path_items

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
DRAWING = FIXTURES / "corpus" / "drawing.png"
REGIONS = json.loads((FIXTURES / "structured" / "drawing-regions.json").read_text(encoding="utf-8"))["regions"]
PLUGIN_IDS = ("steps", "parsons", "image-regions", "timed-drill")
STARTED_AT = "2026-12-07T08:00:05-03:00"
NOW = "2026-12-07T08:00:00-03:00"
DRILL_RESPONSES = [
    {"stimulus_id": "m", "category": "lugar", "response_ms": 850},
    {"stimulus_id": "h", "category": "persona", "response_ms": 1200},
    {"stimulus_id": "l", "category": None, "response_ms": 4000},
]


def _item(seeded: Seeded, type_name: str, body: dict[str, Any], answer: dict[str, Any], quote: str = QUOTE_PLACE) -> dict[str, Any]:
    return {"type": type_name, "unit_id": seeded.leaves[0], "body": body, "answer": answer,
            "citations": [{"passage_id": seeded.passages[0], "quote": quote}]}


def _drill(seeded: Seeded) -> dict[str, Any]:
    body = {"prompt": "¿Lugar o persona?", "categories": ["lugar", "persona"], "time_limit_ms": 4000,
            "stimuli": [{"stimulus_id": "m", "text": "la Mancha"}, {"stimulus_id": "h", "text": "un hidalgo"},
                        {"stimulus_id": "l", "text": "un lugar"}]}
    return _item(seeded, "timed-drill@1", body, {"labels": {"m": "lugar", "h": "persona", "l": "lugar"}}, QUOTE_TIME)


def _parsons(seeded: Seeded) -> dict[str, Any]:
    body = {"prompt": "Ordene", "indent": False, "lines": [{"line_id": "a", "text": "de la Mancha"}, {"line_id": "b", "text": "En un lugar"}]}
    return _item(seeded, "parsons@1", body, {"order": [{"line_id": "b", "indent": 0}, {"line_id": "a", "indent": 0}], "distractors": []})


def _regions(seeded: Seeded, file: str) -> dict[str, Any]:
    body = {"prompt": "Marque", "labels": ["A"], "image": {"source_id": "src", "file": file, "alt": "Tres cajas"}}
    return _item(seeded, "image-regions@1", body, {"regions": [REGIONS[0]]})


def _add(client: TestClient, seeded: Seeded, items: list[dict[str, Any]]) -> Any:
    return client.post("/api/v1/add_items", json={"subject_id": seeded.subject_id, "path_id": PATH_ID, "items": items})


def test_catalog_lists_five_types(client: TestClient) -> None:
    seeded = seed_path_items(client)
    catalog = call(client, "get_item_types", {"subject_id": seeded.subject_id, "path_id": PATH_ID})["item_types"]
    names = {entry["type"] for entry in catalog}
    assert {"steps@1", "parsons@1", "image-regions@1", "timed-drill@1"} <= names
    drill = next(entry for entry in catalog if entry["type"] == "timed-drill@1")
    assert drill["needs"]["devices"] == []
    assert drill["grade"] == {"recipe": "drill"}


def test_drill_response_times_in_history(client: TestClient, test_settings: Settings) -> None:
    seeded = seed_path_items(client)
    item_id = _add(client, seeded, [_drill(seeded)]).json()["item_ids"][0]
    call(client, "_test/clock", {"now": NOW})
    call(client, "_test/prebuild", {"subject_id": seeded.subject_id, "path_id": PATH_ID})
    session = call(client, "get_today", {"subject_id": seeded.subject_id, "device": "phone"})
    body = {"subject_id": seeded.subject_id, "session_id": session["session_id"], "item_id": item_id, "context": "review",
            "content": {"responses": DRILL_RESPONSES}, "started_at": STARTED_AT, "seconds": 9}
    graded = call(client, "submit_input", body)
    assert graded["grade"]["score"] == pytest.approx(2 / 3)
    conn = sqlite3.connect(database_path(test_settings.home, seeded.subject_id))
    try:
        stored = json.loads(conn.execute("SELECT content_json FROM input WHERE item_id = ?", (item_id,)).fetchone()[0])
    finally:
        conn.close()
    assert [response["response_ms"] for response in stored["responses"]] == [850, 1200, 4000]


def test_image_file_must_exist(client: TestClient) -> None:
    seeded = seed_path_items(client)
    refused = _add(client, seeded, [_regions(seeded, "raw/missing.png")])
    assert refused.status_code == 422, refused.text
    assert refused.json()["errors"][0]["field"] == "items[0].body.image.file"
    assert refused.json()["errors"][0]["code"] == "schema_violation"


def test_image_file_that_exists_is_accepted(client: TestClient, test_settings: Settings) -> None:
    seeded = seed_path_items(client)
    raw = test_settings.home / "subjects" / seeded.subject_id / "files" / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    (raw / "drawing.png").write_bytes(DRAWING.read_bytes())
    assert _add(client, seeded, [_regions(seeded, "raw/drawing.png")]).status_code == 200
    escaped = _add(client, seeded, [_regions(seeded, "../../../registry.json")])
    assert escaped.status_code == 422


def test_answer_must_fit_the_body(client: TestClient) -> None:
    seeded = seed_path_items(client)
    wrong_line = _parsons(seeded)
    wrong_line["answer"]["order"][0]["line_id"] = "zzz"
    wrong_category = _drill(seeded)
    wrong_category["answer"]["labels"]["m"] = "animal"
    fields = [error["field"] for error in _add(client, seeded, [wrong_line, wrong_category]).json()["errors"]]
    assert fields == ["items[0].answer.order[0].line_id", "items[1].answer.labels.m"]


def test_step_recipe_must_fit_the_input_kind(client: TestClient) -> None:
    seeded = seed_path_items(client)
    body = {"prompt": "P", "steps": [{"step_id": "s1", "prompt": "Q", "input_kind": "number", "unit": "m"}]}
    answer = {"steps": [{"step_id": "s1", "recipe": "text", "answer": {"accepted": ["1"]}}]}
    refused = _add(client, seeded, [_item(seeded, "steps@1", body, answer)])
    assert [error["field"] for error in refused.json()["errors"]] == ["items[0].answer.steps[0].recipe"]


@pytest.mark.parametrize("plugin_id", PLUGIN_IDS)
def test_each_plugin_passes_kit_check(plugin_id: str) -> None:
    report = run_checks(BUILTIN_PLUGINS_DIR / plugin_id)
    assert [check for check in report.checks if check.status != CheckStatus.PASSED] == []
    assert len([check for check in report.checks if check.id.startswith("grade")]) >= 1
