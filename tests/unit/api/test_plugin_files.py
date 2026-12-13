import json
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from organon.api.app import create_app
from organon.kit.harness_server import harness_response
from organon.kit.manifest import Manifest, PluginKind, load_manifest
from organon.kit.new import new_plugin
from organon.plugins.files import WEBRTC_GUARD
from organon.settings import Settings

VERSION = "1.0.0"
TEST_ORIGIN = "http://testserver"


def _install(home: Path, kind: PluginKind, plugin_id: str) -> Path:
    parent = home / "plugins" / plugin_id
    parent.mkdir(parents=True)
    return new_plugin(kind, plugin_id, parent).rename(parent / VERSION)


def _expected_policy(base: str, script: str) -> str:
    return (
        f"default-src 'none'; script-src {script}; style-src {base} 'unsafe-inline'; img-src {base} data: blob:; "
        f"media-src {base} blob:; font-src {base}; connect-src {base}; worker-src blob:; frame-ancestors 'self'; "
        "base-uri 'none'; form-action 'none'"
    )


def test_csp_header_of_plugin_file(settings: Settings) -> None:
    _install(settings.home, PluginKind.ITEM_TYPE, "t-item")
    response = TestClient(create_app(settings)).get(f"/plugins/t-item/{VERSION}/frame/index.html")
    base = f"{TEST_ORIGIN}/plugins/t-item/{VERSION}/"
    assert response.status_code == 200
    assert response.headers["content-security-policy"] == _expected_policy(base, base)
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["access-control-allow-origin"] == "*"
    assert response.headers["cross-origin-resource-policy"] == "cross-origin"
    assert response.headers["cache-control"] == "public, max-age=31536000, immutable"


def test_runner_gets_wasm_unsafe_eval(settings: Settings) -> None:
    _install(settings.home, PluginKind.CODE_RUNNER, "t-runner")
    _install(settings.home, PluginKind.ITEM_TYPE, "t-item")
    client = TestClient(create_app(settings))
    runner_policy = client.get(f"/plugins/t-runner/{VERSION}/frame/main.js").headers["content-security-policy"]
    item_policy = client.get(f"/plugins/t-item/{VERSION}/frame/main.js").headers["content-security-policy"]
    runner_base = f"{TEST_ORIGIN}/plugins/t-runner/{VERSION}/"
    assert runner_policy == _expected_policy(runner_base, f"{runner_base} 'wasm-unsafe-eval'")
    assert "'wasm-unsafe-eval'" not in item_policy


@pytest.mark.parametrize("name", ["extra.js", "extra.mjs", "EXTRA.JS", "extra.js.gz", "data:x.js", "DATA:x.js", "data:x.mjs"])
def test_each_script_starts_with_the_webrtc_guard(settings: Settings, name: str) -> None:
    folder = _install(settings.home, PluginKind.ITEM_TYPE, "t-item")
    (folder / "frame" / name).write_bytes(b"export const a = 1;")
    client = TestClient(create_app(settings))
    response = client.get(f"/plugins/t-item/{VERSION}/frame/{name}", headers={"range": "bytes=200-"})
    assert response.status_code == 200
    assert response.content == WEBRTC_GUARD + b"export const a = 1;"
    assert response.headers["content-type"].endswith("javascript; charset=utf-8")
    assert response.headers["content-security-policy"].startswith("default-src 'none'; ")


@pytest.mark.parametrize("name", ["extra.js", "data:x.js", "data:x.html", "extra.unknown"])
def test_kit_harness_serves_a_plugin_file_as_the_server_does(settings: Settings, name: str) -> None:
    folder = _install(settings.home, PluginKind.ITEM_TYPE, "t-item")
    (folder / "frame" / name).write_bytes(b"new RTCPeerConnection();")
    url = f"/plugins/t-item/{VERSION}/frame/{name}"
    served = TestClient(create_app(settings)).get(url)
    kit = harness_response(load_manifest(folder), TEST_ORIGIN, url)
    assert kit.body == served.content
    assert served.headers["content-type"].startswith(kit.content_type)


def test_other_files_are_served_unchanged(settings: Settings) -> None:
    folder = _install(settings.home, PluginKind.ITEM_TYPE, "t-item")
    response = TestClient(create_app(settings)).get(f"/plugins/t-item/{VERSION}/frame/index.html")
    assert response.content == (folder / "frame" / "index.html").read_bytes()


def test_path_traversal_is_404(settings: Settings) -> None:
    _install(settings.home, PluginKind.ITEM_TYPE, "x")
    (settings.home / "registry.json").write_text(json.dumps({"subjects": []}), encoding="utf-8")
    client = TestClient(create_app(settings))
    assert client.get("/plugins/x/1.0.0/../../registry.json").status_code == 404
    assert client.get("/plugins/x/1.0.0/%2e%2e/%2e%2e/%2e%2e/registry.json").status_code == 404
    assert client.get("/plugins/x/%2e%2e/plugin.json").status_code == 404


def test_pages_that_mount_frames_allow_only_same_origin_frames(test_settings: Settings, tmp_path: Path) -> None:
    folder = new_plugin(PluginKind.TOOL, "t-tool", tmp_path)
    client = TestClient(create_app(test_settings))
    harness = client.get("/_test/harness", params={"dir": str(folder), "mode": "frame"})
    assert harness.status_code == 200
    assert client.get("/").headers["content-security-policy"] == "frame-src 'self'"
    assert harness.headers["content-security-policy"] == "frame-src 'self'"
    frame_file = client.get(harness.text.split('data-src="', 1)[1].split('"', 1)[0])
    assert frame_file.headers["content-security-policy"].startswith("default-src 'none'; ")


IMPORT_PATTERN = re.compile(r'^import .* from "\./([^"]+)";$', re.MULTILINE)


def _module_graph(start: str, manifest: Manifest) -> dict[str, int]:
    pending = [start]
    statuses: dict[str, int] = {}
    while pending:
        name = pending.pop()
        if name in statuses:
            continue
        response = harness_response(manifest, TEST_ORIGIN, f"/js/{name}")
        statuses = {**statuses, name: response.status}
        pending = [*pending, *IMPORT_PATTERN.findall(response.body.decode("utf-8"))]
    return statuses


def test_kit_harness_serves_every_module_that_frame_host_imports(tmp_path: Path) -> None:
    manifest = load_manifest(new_plugin(PluginKind.TOOL, "t-tool", tmp_path))
    statuses = _module_graph("frame-host.js", manifest)
    assert {"frame-host.js", "api.js", "heartbeat.js"} <= statuses.keys()
    assert set(statuses.values()) == {200}


def test_kit_harness_refuses_paths_outside_the_static_folder(tmp_path: Path) -> None:
    manifest = load_manifest(new_plugin(PluginKind.TOOL, "t-tool", tmp_path))
    assert harness_response(manifest, TEST_ORIGIN, "/js/../../settings.py").status == 404
    assert harness_response(manifest, TEST_ORIGIN, "/js/missing.js").status == 404
