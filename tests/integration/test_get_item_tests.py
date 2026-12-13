from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.integration.corpus_api import add_markdown, call, new_subject, outline_leaves
from tests.integration.item_seeds import PATH_ID, flashcard, put_path
from tests.integration.test_study_api import STARTED_AT

QUOTE = "En un lugar de la Mancha"
HIDDEN_CODE = "assert total([-1, 1]) == 0"
LIMITS = {"time_ms": 3000, "memory_mb": 128}
TESTS = [
    {"name": "empty list", "code": "assert total([]) == 0", "hidden": False},
    {"name": "three numbers", "code": "assert total([1, 2, 3]) == 6", "hidden": False},
    {"name": "negative numbers", "code": HIDDEN_CODE, "hidden": True},
]
STATUS_INVALID = 422
STATUS_NOT_FOUND = 404


def code_item(unit_id: str, passage_id: str) -> dict[str, Any]:
    return {
        "type": "code-exercise@1",
        "unit_id": unit_id,
        "body": {
            "prompt": "Write `total(xs)`.",
            "language": "python",
            "starter_files": {"solution.py": "def total(xs):\n    pass\n"},
            "entry": "solution.py",
        },
        "answer": {"tests": TESTS, "limits": LIMITS},
        "citations": [{"passage_id": passage_id, "quote": QUOTE}],
    }


class Seeded:
    def __init__(self, client: TestClient) -> None:
        self.client = client
        self.subject_id = new_subject(client)
        source_id, job = add_markdown(client, self.subject_id)
        assert job["state"] == "done", job
        unit_id = outline_leaves(client, self.subject_id, source_id)[0]["unit_id"]
        put_path(client, self.subject_id, [unit_id])
        for plugin_id in ("python-wasm", "code-exercise"):
            body = {"subject_id": self.subject_id, "path_id": PATH_ID, "plugin_id": plugin_id, "major": 1}
            call(client, "enable_plugin", body)
        unit = call(client, "get_unit", {"subject_id": self.subject_id, "unit_id": unit_id, "format": "passages"})
        passage_id = unit["passages"][0]["passage_id"]
        items = [code_item(unit_id, passage_id), flashcard(client, self.subject_id, unit_id)]
        added = call(client, "add_items", {"subject_id": self.subject_id, "path_id": PATH_ID, "items": items})
        self.code_id, self.card_id = added["item_ids"]

    def tests(self, item_id: str, scope: str, session_id: str | None) -> Any:
        body = {"subject_id": self.subject_id, "item_id": item_id, "scope": scope, "session_id": session_id}
        return self.client.post("/api/v1/get_item_tests", json=body)

    def open_session(self, item_id: str) -> str:
        body = {"subject_id": self.subject_id, "item_id": item_id, "context": "practice", "device": "computer"}
        return call(self.client, "open_item", body)["session_id"]


@pytest.fixture
def seeded(client: TestClient) -> Seeded:
    return Seeded(client)


def test_visible_scope_hides_hidden_tests(seeded: Seeded) -> None:
    answer = seeded.tests(seeded.code_id, "visible", None)
    assert answer.status_code == 200, answer.text
    payload = answer.json()
    assert [test["name"] for test in payload["tests"]] == ["empty list", "three numbers"]
    assert all(test["hidden"] is False for test in payload["tests"])
    assert HIDDEN_CODE not in answer.text
    assert payload["limits"] == {**LIMITS, "output_kb": 16}


def test_all_scope_needs_current_session(seeded: Seeded) -> None:
    refused = seeded.tests(seeded.code_id, "all", "no-session")
    assert refused.status_code == STATUS_INVALID
    assert refused.json()["errors"][0]["code"] == "schema_violation"
    assert refused.json()["errors"][0]["field"] == "scope"
    assert seeded.tests(seeded.code_id, "all", None).status_code == STATUS_INVALID
    other_session = seeded.open_session(seeded.card_id)
    assert seeded.tests(seeded.code_id, "all", other_session).status_code == STATUS_INVALID


def test_all_scope_returns_hidden_tests_in_a_session_that_holds_the_item(seeded: Seeded) -> None:
    session_id = seeded.open_session(seeded.code_id)
    answer = seeded.tests(seeded.code_id, "all", session_id)
    assert answer.status_code == 200, answer.text
    assert [test["hidden"] for test in answer.json()["tests"]] == [False, False, True]


def test_unknown_item_and_other_type_are_refused(seeded: Seeded) -> None:
    missing = seeded.tests("no-item", "visible", None)
    assert (missing.status_code, missing.json()["errors"][0]["code"]) == (STATUS_NOT_FOUND, "unknown_item")
    other = seeded.tests(seeded.card_id, "visible", None)
    assert (other.status_code, other.json()["errors"][0]["code"]) == (STATUS_INVALID, "item_type_not_enabled")


def test_submit_grades_with_the_tests_recipe_and_hides_hidden_code(seeded: Seeded) -> None:
    session_id = seeded.open_session(seeded.code_id)
    result = {
        "tests": [
            {"name": "empty list", "passed": True, "message": ""},
            {"name": "three numbers", "passed": True, "message": ""},
            {"name": "negative numbers", "passed": True, "message": ""},
        ],
        "stdout": "",
        "stderr": "",
        "timed_out": False,
        "memory_exceeded": False,
    }
    body = {
        "subject_id": seeded.subject_id,
        "session_id": session_id,
        "item_id": seeded.code_id,
        "context": "practice",
        "content": {"files": {"solution.py": "def total(xs):\n    return sum(xs)\n"}, "result": result},
        "started_at": STARTED_AT,
        "seconds": 5,
    }
    answer = seeded.client.post("/api/v1/submit_input", json=body)
    assert answer.status_code == 200, answer.text
    payload = answer.json()
    assert payload["grade"]["score"] == 1.0
    assert payload["grade"]["feedback"].endswith("Hidden tests: 1 of 1 passed.")
    assert [test["name"] for test in payload["correct_answer"]["tests"]] == ["empty list", "three numbers"]
    assert HIDDEN_CODE not in answer.text
