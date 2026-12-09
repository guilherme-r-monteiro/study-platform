from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from organon.api.app import create_app
from organon.settings import Settings

EXAMPLE = Path(__file__).resolve().parents[2] / "plugin-kit" / "examples" / "circuit-board"
PLUGIN = "circuit-board"
TOOL_TASK = "tool-task@1"


@pytest.fixture
def client(test_settings: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(test_settings)) as running:
        yield running


@pytest.fixture
def origin(test_settings: Settings) -> dict[str, str]:
    return {"Origin": f"http://127.0.0.1:{test_settings.port}"}


def _call(client: TestClient, op: str, body: dict, headers: dict | None = None) -> tuple[int, dict]:
    response = client.post(f"/api/v1/{op}", json=body, headers=headers)
    return response.status_code, response.json()


def _subject_with_paths(client: TestClient) -> str:
    subject_id = _call(client, "create_subject", {"title": "Electronics", "language": "en"})[1]["subject_id"]
    for path_id in ("p-elec", "p-other"):
        assert _call(client, "_test/create_path_row", {"subject_id": subject_id, "path_id": path_id, "title": path_id})[0] == 200
    return subject_id


def _enable(client: TestClient, subject_id: str) -> tuple[int, dict]:
    return _call(client, "enable_plugin", {"subject_id": subject_id, "path_id": "p-elec", "plugin_id": PLUGIN, "major": 1})


def _confirm() -> dict:
    return {"plugin_id": PLUGIN, "version": "1.0.0", "decision": "confirm"}


def _tool_task(client: TestClient, subject_id: str, path_id: str) -> dict:
    catalog = _call(client, "get_item_types", {"subject_id": subject_id, "path_id": path_id})[1]["item_types"]
    return next(item for item in catalog if item["type"] == TOOL_TASK)


def _installed(client: TestClient) -> dict:
    status, body = _call(client, "install_plugin", {"source_path": str(EXAMPLE)})
    assert status == 200, body
    return body


def test_enable_refused_until_confirmed(client: TestClient, origin: dict) -> None:
    subject_id = _subject_with_paths(client)
    installed = _installed(client)
    assert installed["state"] == "awaiting_confirmation"
    assert installed["server_parts"] == ["worker/checks.py", "worker/solver.py"]
    status, body = _enable(client, subject_id)
    assert (status, body["errors"][0]["code"]) == (409, "plugin_not_confirmed")
    status, body = _call(client, "confirm_plugin", _confirm())
    assert (status, body["errors"][0]["code"]) == (403, "confirmation_required_from_web")
    assert _call(client, "confirm_plugin", _confirm(), origin) == (200, {"state": "confirmed"})
    status, body = _enable(client, subject_id)
    assert status == 200
    assert {"plugin_id": PLUGIN, "major": 1} in body["enabled"]


def test_catalog_has_tool_needs(client: TestClient, origin: dict) -> None:
    subject_id = _subject_with_paths(client)
    _installed(client)
    assert _call(client, "confirm_plugin", _confirm(), origin)[0] == 200
    assert _enable(client, subject_id)[0] == 200
    entry = _tool_task(client, subject_id, "p-elec")
    assert (entry["view"], entry["view_url"]) == ("tool", None)
    assert [tool["tool"] for tool in entry["tools"]] == ["circuit-board@1"]
    assert entry["tools"][0]["needs"]["devices"] == ["wide-screen"]
    assert sorted(entry["tools"][0]["checks"]) == ["led_lit", "part_count", "probe_in_range"]
    assert _tool_task(client, subject_id, "p-other")["tools"] == []
