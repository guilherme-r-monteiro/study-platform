from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from organon.api.app import create_app
from organon.kit.manifest import PluginKind
from organon.kit.new import new_plugin
from organon.plugins.core import CORE_ITEM_TYPES
from organon.settings import Settings

TAILSCALE = {"Tailscale-User-Login": "someone@example.org"}
CORE_ENABLED = [{"plugin_id": plugin_id, "major": 1} for plugin_id in CORE_ITEM_TYPES]
CORE_TYPES = [f"{plugin_id}@1" for plugin_id in CORE_ITEM_TYPES]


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


def _seed_paths(client: TestClient) -> str:
    subject_id = _call(client, "create_subject", {"title": "Spanish", "language": "es"})[1]["subject_id"]
    for path_id in ("path-a", "path-b"):
        assert _call(client, "_test/create_path_row", {"subject_id": subject_id, "path_id": path_id, "title": path_id})[0] == 200
    return subject_id


def _install(client: TestClient, tmp_path: Path, kind: PluginKind, plugin_id: str) -> dict:
    source = new_plugin(kind, plugin_id, tmp_path / "sources")
    status, body = _call(client, "install_plugin", {"source_path": str(source)})
    assert status == 200, body
    return body


def _enable(client: TestClient, subject_id: str, plugin_id: str, path_id: str = "path-a") -> tuple[int, dict]:
    return _call(client, "enable_plugin", {"subject_id": subject_id, "path_id": path_id, "plugin_id": plugin_id, "major": 1})


def _types(client: TestClient, subject_id: str, path_id: str) -> list[str]:
    catalog = _call(client, "get_item_types", {"subject_id": subject_id, "path_id": path_id})[1]["item_types"]
    return [item["type"] for item in catalog]


def _confirm(plugin_id: str, decision: str = "confirm") -> dict:
    return {"plugin_id": plugin_id, "version": "1.0.0", "decision": decision}


def test_enable_before_confirm_is_409(client: TestClient, tmp_path: Path, origin: dict) -> None:
    subject_id = _seed_paths(client)
    assert _install(client, tmp_path, PluginKind.INGESTOR, "reader")["state"] == "awaiting_confirmation"
    status, body = _enable(client, subject_id, "reader")
    assert (status, body["errors"][0]["code"]) == (409, "plugin_not_confirmed")
    assert _call(client, "confirm_plugin", _confirm("reader"), origin) == (200, {"state": "confirmed"})
    assert _enable(client, subject_id, "reader") == (200, {"enabled": [*CORE_ENABLED, {"plugin_id": "reader", "major": 1}]})
    assert _enable(client, subject_id, "reader") == (200, {"enabled": [*CORE_ENABLED, {"plugin_id": "reader", "major": 1}]})
    status, body = _call(client, "confirm_plugin", _confirm("reader"), origin)
    assert (status, body["errors"][0]["code"]) == (409, "version_conflict")
    listed = _call(client, "list_plugins", {"subject_id": subject_id})[1]["plugins"]
    assert [(p["plugin_id"], p["state"], p["paths"]) for p in listed if p["plugin_id"] == "reader"] == [("reader", "confirmed", ["path-a"])]


@pytest.mark.parametrize(
    ("headers", "code"),
    [
        (None, "confirmation_required_from_web"),
        ({"Origin": "http://evil.example"}, "confirmation_required_from_web"),
        ({"Origin": "null"}, "origin_not_allowed"),
    ],
)
def test_confirm_without_origin_is_403(client: TestClient, tmp_path: Path, headers: dict | None, code: str) -> None:
    _install(client, tmp_path, PluginKind.INGESTOR, "reader")
    status, body = _call(client, "confirm_plugin", _confirm("reader"), headers)
    assert (status, body["errors"][0]["code"]) == (403, code)


def test_confirm_with_tailscale_header_is_403(client: TestClient, tmp_path: Path, origin: dict) -> None:
    _install(client, tmp_path, PluginKind.INGESTOR, "reader")
    status, body = _call(client, "confirm_plugin", _confirm("reader"), origin | TAILSCALE)
    assert (status, body["errors"][0]["code"]) == (403, "confirmation_required_from_web")


def test_install_through_private_network_is_403(client: TestClient, tmp_path: Path) -> None:
    status, _ = _call(client, "install_plugin", {"source_path": str(tmp_path)}, TAILSCALE)
    assert status == 403


def test_reject_removes_folder(client: TestClient, tmp_path: Path, origin: dict, test_settings: Settings) -> None:
    subject_id = _seed_paths(client)
    _install(client, tmp_path, PluginKind.INGESTOR, "reader")
    assert _call(client, "confirm_plugin", _confirm("reader", "reject"), origin) == (200, {"state": "rejected"})
    assert not (test_settings.home / "plugins" / "reader").exists()
    assert _enable(client, subject_id, "reader")[0] == 404


def test_unknown_path_and_plugin(client: TestClient, tmp_path: Path) -> None:
    subject_id = _seed_paths(client)
    _install(client, tmp_path, PluginKind.ITEM_TYPE, "quiz")
    assert _enable(client, subject_id, "quiz", "path-z")[1]["errors"][0]["code"] == "unknown_path"
    assert _enable(client, subject_id, "nothing")[1]["errors"][0]["code"] == "unknown_plugin"


def test_item_type_enabled_for_one_path_only(client: TestClient, tmp_path: Path) -> None:
    subject_id = _seed_paths(client)
    installed = _install(client, tmp_path, PluginKind.ITEM_TYPE, "quiz")
    assert (installed["state"], installed["server_parts"]) == ("confirmed", [])
    _enable(client, subject_id, "quiz")
    catalog = _call(client, "get_item_types", {"subject_id": subject_id, "path_id": "path-a"})[1]["item_types"]
    assert [item["type"] for item in catalog] == [*CORE_TYPES, "quiz@1"]
    assert catalog[-1]["view_url"] == "/plugins/quiz/1.0.0/frame/index.html"
    assert catalog[-1]["grade"] == {"recipe": "exact"}
    assert catalog[-1]["thresholds"] == {"fail_below": 0.5, "pass_at": 1.0}
    assert catalog[-1]["schemas"]["input"]["type"] == "object"
    assert _types(client, subject_id, "path-b") == CORE_TYPES
    disabled = _call(client, "disable_plugin", {"subject_id": subject_id, "path_id": "path-a", "plugin_id": "quiz", "major": 1})
    assert disabled == (200, {"enabled": CORE_ENABLED})
    assert _types(client, subject_id, "path-a") == CORE_TYPES


def test_duplicate_path_row_is_409(client: TestClient) -> None:
    subject_id = _seed_paths(client)
    body = {"subject_id": subject_id, "path_id": "path-a", "title": "again"}
    assert _call(client, "_test/create_path_row", body)[0] == 409


def _marked_source(tmp_path: Path, plugin_id: str) -> Path:
    source = new_plugin(PluginKind.INGESTOR, plugin_id, tmp_path / "sources")
    script = source / "worker" / "main.py"
    marker = str(tmp_path / "ran")
    script.write_text(f"open({marker!r}, 'w').close()\n{script.read_text(encoding='utf-8')}", encoding="utf-8")
    return source


def test_worker_checks_run_after_confirmation(client: TestClient, tmp_path: Path, origin: dict) -> None:
    source = _marked_source(tmp_path, "later")
    assert _call(client, "install_plugin", {"source_path": str(source)})[0] == 200
    assert not (tmp_path / "ran").exists()
    assert _call(client, "confirm_plugin", _confirm("later"), origin) == (200, {"state": "confirmed"})
    assert (tmp_path / "ran").exists()
    assert _call(client, "list_plugins", {})[1]["plugins"][0]["passed_checks"] > 4


def test_failed_worker_check_at_confirm_rejects(
    client: TestClient, tmp_path: Path, origin: dict, test_settings: Settings
) -> None:
    source = _marked_source(tmp_path, "broken")
    (source / "worker" / "main.py").write_text("raise SystemExit(1)", encoding="utf-8")
    assert _call(client, "install_plugin", {"source_path": str(source)})[0] == 200
    status, body = _call(client, "confirm_plugin", _confirm("broken"), origin)
    assert status == 422
    assert "worker.health" in [error["field"] for error in body["errors"]]
    assert _call(client, "list_plugins", {})[1]["plugins"][0]["state"] == "rejected"
    assert not (test_settings.home / "plugins" / "broken").exists()
