from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from organon.kit.manifest import PluginKind
from organon.kit.new import new_plugin
from organon.plugins.index_file import PluginIndex, PluginState
from organon.settings import Settings


def _call(client: TestClient, op: str, body: dict) -> dict:
    response = client.post(f"/api/v1/{op}", json=body)
    assert response.status_code == 200, response.text
    return response.json()


@pytest.fixture
def subject_id(client: TestClient) -> str:
    subject_id = _call(client, "create_subject", {"title": "Spanish", "language": "es"})["subject_id"]
    for path_id in ("path-a", "path-b"):
        _call(client, "_test/create_path_row", {"subject_id": subject_id, "path_id": path_id, "title": path_id})
    return subject_id


def _install(client: TestClient, tmp_path: Path, plugin_id: str, kind: PluginKind = PluginKind.RENDERER) -> None:
    source = new_plugin(kind, plugin_id, tmp_path / "sources")
    _call(client, "install_plugin", {"source_path": str(source)})


def _toggle(client: TestClient, op: str, subject_id: str, plugin_id: str) -> None:
    _call(client, op, {"subject_id": subject_id, "path_id": "path-a", "plugin_id": plugin_id, "major": 1})


def _renderers(client: TestClient, subject_id: str, path_id: str = "path-a") -> list[dict]:
    return _call(client, "get_renderers", {"subject_id": subject_id, "path_id": path_id})["renderers"]


def test_only_enabled_confirmed_renderers(
    client: TestClient, subject_id: str, tmp_path: Path, test_settings: Settings
) -> None:
    _install(client, tmp_path, "upper-renderer")
    _install(client, tmp_path, "quiz", PluginKind.ITEM_TYPE)
    _toggle(client, "enable_plugin", subject_id, "upper-renderer")
    _toggle(client, "enable_plugin", subject_id, "quiz")

    assert _renderers(client, subject_id) == [
        {
            "plugin_id": "upper-renderer",
            "version": "1.0.0",
            "languages": ["upper"],
            "view_url": "/plugins/upper-renderer/1.0.0/frame/index.html",
        }
    ]
    assert _renderers(client, subject_id, "path-b") == []

    index = PluginIndex(test_settings.home)
    entry = index.find("upper-renderer", "1.0.0")
    assert entry is not None
    index.put(entry.model_copy(update={"state": PluginState.AWAITING_CONFIRMATION}))
    assert _renderers(client, subject_id) == []


def test_last_enabled_wins_for_one_language(client: TestClient, subject_id: str, tmp_path: Path) -> None:
    for plugin_id in ("first-upper", "second-upper"):
        _install(client, tmp_path, plugin_id)
        _toggle(client, "enable_plugin", subject_id, plugin_id)

    assert [renderer["plugin_id"] for renderer in _renderers(client, subject_id)] == ["second-upper"]

    _toggle(client, "disable_plugin", subject_id, "first-upper")
    _toggle(client, "enable_plugin", subject_id, "first-upper")
    assert [renderer["plugin_id"] for renderer in _renderers(client, subject_id)] == ["first-upper"]
