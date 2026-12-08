import sqlite3
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from organon.kit.manifest import PluginKind
from organon.kit.new import new_plugin
from organon.plugins import core
from organon.settings import Settings
from organon.store.db import database_path
from tests.integration.corpus_api import add_markdown, call, new_subject, outline_leaves

CORE_TYPES = ("flashcard", "choice", "typed-answer")


def _week(minutes: int) -> dict[str, int]:
    return {day: minutes for day in ("mon", "tue", "wed", "thu", "fri", "sat", "sun")}


def _document(units: list[str], path_id: str = "spanish-travel", goal: str = "travel") -> dict[str, Any]:
    return {
        "schema_version": 1,
        "id": path_id,
        "title": "Spanish",
        "goal": goal,
        "time_target": {"valid_from": "2026-12-01", "minutes": _week(30)},
        "units": units,
    }


def _corpus(client: TestClient) -> tuple[str, list[str]]:
    subject_id = new_subject(client)
    source_id, job = add_markdown(client, subject_id)
    assert job["state"] == "done", job
    return subject_id, [leaf["unit_id"] for leaf in outline_leaves(client, subject_id, source_id)]


def _put(client: TestClient, subject_id: str, document: dict[str, Any], **fields: Any) -> Any:
    return call(client, "put_path", {"subject_id": subject_id, "document": document, **fields})


def _get(client: TestClient, subject_id: str, path_id: str = "spanish-travel", **fields: Any) -> Any:
    return call(client, "get_path", {"subject_id": subject_id, "path_id": path_id, **fields})


def _count(settings: Settings, subject_id: str, table: str) -> int:
    conn = sqlite3.connect(database_path(settings.home, subject_id))
    try:
        return conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
    finally:
        conn.close()


def test_put_path_twice_gives_version_2_and_keeps_version_1(client: TestClient) -> None:
    subject_id, leaves = _corpus(client)
    assert _put(client, subject_id, _document(leaves[:2])) == {"path_id": "spanish-travel", "version": 1}
    assert _put(client, subject_id, _document([leaves[0], leaves[2]]))["version"] == 2
    current = _get(client, subject_id)
    first = _get(client, subject_id, version=1)
    assert (current["version"], current["current_version"]) == (2, 2)
    assert [unit["unit_id"] for unit in current["units"]] == [leaves[0], leaves[2]]
    assert (first["version"], first["current_version"]) == (1, 2)
    assert [unit["unit_id"] for unit in first["units"]] == leaves[:2]
    assert [unit["ordinal"] for unit in first["units"]] == [0, 1]
    assert all(unit["title"] and unit["minutes"] > 0 for unit in first["units"])
    missing = client.post("/api/v1/get_path", json={"subject_id": subject_id, "path_id": "spanish-travel", "version": 3})
    assert missing.status_code == 404


def test_base_version_conflict(client: TestClient) -> None:
    subject_id, leaves = _corpus(client)
    _put(client, subject_id, _document(leaves[:2]))
    _put(client, subject_id, _document(leaves[:2]), base_version=1)
    body = {"subject_id": subject_id, "document": _document(leaves[:1]), "base_version": 1}
    response = client.post("/api/v1/put_path", json=body)
    assert (response.status_code, response.json()["errors"][0]["code"]) == (409, "version_conflict")
    assert _get(client, subject_id)["current_version"] == 2


def test_rejected_document_stores_nothing(client: TestClient, test_settings: Settings) -> None:
    subject_id, leaves = _corpus(client)
    response = client.post(
        "/api/v1/put_path", json={"subject_id": subject_id, "document": _document([leaves[0], "u-none"])}
    )
    assert response.status_code == 422
    assert [(e["field"], e["code"]) for e in response.json()["errors"]] == [("/units/1", "unknown_unit")]
    assert _count(test_settings, subject_id, "path") == 0
    unknown = client.post("/api/v1/get_path", json={"subject_id": subject_id, "path_id": "spanish-travel"})
    assert (unknown.status_code, unknown.json()["errors"][0]["code"]) == (404, "unknown_path")


def test_settings_change_adds_time_target_rows_and_no_version(client: TestClient, test_settings: Settings) -> None:
    subject_id, leaves = _corpus(client)
    call(client, "_test/clock", {"now": "2026-12-11T08:00:00-03:00"})
    _put(client, subject_id, _document(leaves[:2]) | {"deadline": "2027-02-05"})
    assert _count(test_settings, subject_id, "time_target") == 7
    settings = call(
        client,
        "update_path_settings",
        {
            "subject_id": subject_id,
            "path_id": "spanish-travel",
            "deadline": None,
            "time_target": {"valid_from": "2026-12-10", "minutes": _week(45)},
            "voice": {"voice": "em_alex", "language": "es"},
        },
    )
    assert settings == {
        "path_id": "spanish-travel",
        "deadline": None,
        "desired_retention": 0.9,
        "time_target": {"valid_from": "2026-12-10", "minutes": _week(45)},
        "voice": {"voice": "em_alex", "language": "es"},
    }
    path = _get(client, subject_id)
    assert (path["current_version"], _count(test_settings, subject_id, "time_target")) == (1, 14)
    assert [row["valid_from"] for row in path["time_target_history"]] == ["2026-12-01", "2026-12-10"]
    kept = call(
        client,
        "update_path_settings",
        {"subject_id": subject_id, "path_id": "spanish-travel", "desired_retention": 0.85},
    )
    assert (kept["desired_retention"], kept["voice"]["voice"]) == (0.85, "em_alex")


def test_target_that_starts_later_is_shown_until_one_is_valid(client: TestClient) -> None:
    subject_id, leaves = _corpus(client)
    call(client, "_test/clock", {"now": "2026-11-01T08:00:00-03:00"})
    _put(client, subject_id, _document(leaves[:1]))
    assert _get(client, subject_id)["time_target"]["valid_from"] == "2026-12-01"


def test_two_paths_and_active_choice(client: TestClient) -> None:
    subject_id, leaves = _corpus(client)
    _put(client, subject_id, _document(leaves[:2]))
    _put(client, subject_id, _document(leaves[2:3], "spanish-test", "written test"))
    chosen = {"subject_id": subject_id, "path_id": "spanish-test"}
    assert call(client, "set_active_path", chosen) == chosen
    paths = call(client, "list_paths", {"subject_id": subject_id})["paths"]
    assert [(p["path_id"], p["goal"], p["unit_count"], p["active"]) for p in paths] == [
        ("spanish-travel", "travel", 2, False),
        ("spanish-test", "written test", 1, True),
    ]
    listed = call(client, "list_subjects", {})["subjects"][0]["paths"]
    assert listed == [
        {"path_id": "spanish-travel", "title": "Spanish", "active": False},
        {"path_id": "spanish-test", "title": "Spanish", "active": True},
    ]
    unknown = client.post("/api/v1/set_active_path", json={"subject_id": subject_id, "path_id": "none"})
    assert unknown.status_code == 404
    assert call(client, "get_active", {}) == chosen


def test_core_item_types_enabled_on_new_path(
    client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(core, "CORE_ITEM_TYPES", CORE_TYPES)
    installed = {plugin["plugin_id"] for plugin in call(client, "list_plugins", {})["plugins"]}
    for plugin_id in CORE_TYPES:
        if plugin_id not in installed:
            source = new_plugin(PluginKind.ITEM_TYPE, plugin_id, tmp_path / "sources")
            call(client, "install_plugin", {"source_path": str(source)})
    subject_id, leaves = _corpus(client)
    _put(client, subject_id, _document(leaves[:1]))
    listed = call(client, "get_item_types", {"subject_id": subject_id, "path_id": "spanish-travel"})["item_types"]
    assert [item["type"] for item in listed] == ["flashcard@1", "choice@1", "typed-answer@1"]


def test_path_schema_by_version(client: TestClient) -> None:
    found = call(client, "get_path_schema", {"version": 1})
    assert (found["version"], found["schema"]["$schema"]) == (1, "https://json-schema.org/draft/2020-12/schema")
    missing = client.post("/api/v1/get_path_schema", json={"version": 99})
    assert (missing.status_code, missing.json()["errors"][0]["code"]) == (404, "unknown_schema_version")
