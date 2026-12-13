from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator

from organon.kit.files import read_object
from organon.kit.manifest import load_manifest
from organon.kit.runner import run_checks
from organon.plugins.files import BUILTIN_PLUGINS_DIR

CORE_IDS = ("flashcard", "choice", "typed-answer", "tool-task", "code-exercise", "practice-task")
SEED_ITEMS = [
    ("flashcard", {"front": "¿Dónde vivía el hidalgo?"}, {"back": "En un lugar de la Mancha"}),
    ("flashcard", {"front": "¿Qué no quiere recordar el narrador?"}, {"back": "El nombre del lugar"}),
    (
        "choice",
        {"prompt": "¿Cuándo vivía el hidalgo?", "options": ["Hace mucho tiempo", "No hace mucho tiempo", "En el futuro"]},
        {"correct": [1]},
    ),
    ("typed-answer", {"prompt": "Complete: En un lugar de la ..."}, {"accepted": ["Mancha"]}),
    ("flashcard", {"front": "Primeras palabras del capítulo 2"}, {"back": "Con estas razones"}),
]


@pytest.mark.parametrize("plugin_id", CORE_IDS)
def test_each_builtin_passes_kit_check(plugin_id: str) -> None:
    report = run_checks(BUILTIN_PLUGINS_DIR / plugin_id)
    assert report.passed, report
    assert [check for check in report.checks if check.status != "passed"] == []


def test_new_path_lists_core_types(client: TestClient) -> None:
    subject_id = client.post("/api/v1/create_subject", json={"title": "Spanish", "language": "es"}).json()["subject_id"]
    path = {"subject_id": subject_id, "path_id": "path-a"}
    assert client.post("/api/v1/_test/create_path_row", json={**path, "title": "Path A"}).status_code == 200
    catalog = client.post("/api/v1/get_item_types", json=path).json()["item_types"]
    assert [(item["type"], item["grade"]["recipe"], item["self_rated"]) for item in catalog] == [
        ("flashcard@1", "self", True),
        ("choice@1", "choice", False),
        ("typed-answer@1", "text", False),
        ("numeric@1", "numeric", False),
        ("symbolic@1", "symbolic", False),
        ("tool-task@1", "checks", False),
        ("steps@1", "steps-item", False),
        ("parsons@1", "parsons", False),
        ("image-regions@1", "image-regions", False),
        ("timed-drill@1", "drill", False),
        ("practice-task@1", "metrics", False),
    ]


@pytest.mark.parametrize(("plugin_id", "body", "answer"), SEED_ITEMS)
def test_seed_bodies_are_valid(plugin_id: str, body: dict, answer: dict) -> None:
    folder: Path = BUILTIN_PLUGINS_DIR / plugin_id
    schemas = load_manifest(folder).schemas
    Draft202012Validator(read_object(folder / schemas["body"])).validate(body)
    Draft202012Validator(read_object(folder / schemas["answer"])).validate(answer)
