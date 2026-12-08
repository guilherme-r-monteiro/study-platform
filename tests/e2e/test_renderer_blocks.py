import json
import socket
import threading
import time
from collections.abc import Iterator
from pathlib import Path
from urllib.parse import quote

import httpx
import pytest
import uvicorn
from playwright.sync_api import Page, expect

from organon.api.app import create_app
from organon.kit.manifest import PluginKind
from organon.kit.new import new_plugin
from organon.settings import Settings

START_TIMEOUT_SECONDS = 30
STOP_TIMEOUT_SECONDS = 10
LOOPBACK = "127.0.0.1"
FRAME_TIMEOUT_MS = 10000
MARKDOWN = "```upper\nen un lugar de la mancha\n```\n\n```abc\nX:1\nCDEF|\n```\n\n```broken\nGood <b>day</b>\n```\n"


def _call(base_url: str, op: str, body: dict) -> dict:
    response = httpx.post(f"{base_url}/api/v1/{op}", json=body, timeout=60)
    response.raise_for_status()
    return response.json()


def _renderer_source(folder: Path, plugin_id: str, language: str) -> Path:
    source = new_plugin(PluginKind.RENDERER, plugin_id, folder)
    manifest_path = source / "plugin.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    changed = {**manifest, "kind_fields": {"languages": [language]}}
    manifest_path.write_text(json.dumps(changed), encoding="utf-8")
    return source


def _seed(base_url: str, folder: Path) -> str:
    subject_id = _call(base_url, "create_subject", {"title": "Spanish", "language": "es"})["subject_id"]
    path = {"subject_id": subject_id, "path_id": "path-a"}
    _call(base_url, "_test/create_path_row", {**path, "title": "Path A"})
    for plugin_id, language in (("upper-renderer", "upper"), ("broken-renderer", "broken")):
        source = _renderer_source(folder, plugin_id, language)
        _call(base_url, "install_plugin", {"source_path": str(source)})
        _call(base_url, "enable_plugin", {**path, "plugin_id": plugin_id, "major": 1})
    return subject_id


@pytest.fixture(scope="module")
def render_url(tmp_path_factory: pytest.TempPathFactory) -> Iterator[str]:
    listener = socket.socket()
    listener.bind((LOOPBACK, 0))
    port = listener.getsockname()[1]
    settings = Settings(home=tmp_path_factory.mktemp("render-home"), test_mode=True, port=port)
    server = uvicorn.Server(uvicorn.Config(create_app(settings), log_level="warning"))
    thread = threading.Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
    thread.start()
    deadline = time.monotonic() + START_TIMEOUT_SECONDS
    while not server.started and time.monotonic() < deadline:
        time.sleep(0.1)
    base_url = f"http://{LOOPBACK}:{port}"
    try:
        subject_id = _seed(base_url, tmp_path_factory.mktemp("render-plugins"))
        yield f"{base_url}/_test/render.html?subject={subject_id}&path=path-a&src={quote(MARKDOWN)}"
    finally:
        server.should_exit = True
        thread.join(STOP_TIMEOUT_SECONDS)


def _open(page: Page, render_url: str) -> None:
    page.goto(render_url)
    expect(page.get_by_test_id("render-status")).to_have_text("done", timeout=FRAME_TIMEOUT_MS)


def test_known_language_in_frame(computer_page: Page, render_url: str) -> None:
    _open(computer_page, render_url)

    block = computer_page.get_by_test_id("renderer-upper")
    expect(block.locator("iframe[sandbox=allow-scripts]")).to_have_count(1)
    expect(block.frame_locator("iframe").locator("body")).to_contain_text("EN UN LUGAR DE LA MANCHA")
    expect(block.get_by_test_id("code-upper")).to_be_hidden()


def test_unknown_language_as_code(computer_page: Page, render_url: str) -> None:
    _open(computer_page, render_url)

    expect(computer_page.locator("pre[data-testid=code-abc] code.language-abc")).to_have_text("X:1\nCDEF|\n")
    expect(computer_page.get_by_test_id("renderer-abc")).to_have_count(0)


def test_renderer_error_falls_back_to_code(phone_page: Page, render_url: str) -> None:
    _open(phone_page, render_url)

    block = phone_page.get_by_test_id("renderer-broken")
    block.scroll_into_view_if_needed()
    expect(block.get_by_test_id("renderer-error")).to_contain_text("Renderer error: ", timeout=FRAME_TIMEOUT_MS)
    expect(block.get_by_test_id("code-broken")).to_have_text("Good <b>day</b>\n")
    expect(block.get_by_test_id("code-broken")).to_be_visible()
    expect(block.locator("iframe")).to_have_count(0)
