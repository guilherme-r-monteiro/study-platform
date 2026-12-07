from pathlib import Path

from urllib.parse import urlsplit

from playwright.sync_api import Browser, Page, Route

from organon.kit.harness_server import HarnessMode, HarnessServer
from organon.kit.manifest import PluginKind, load_manifest
from organon.kit.new import new_plugin

READY_TIMEOUT_MS = 10000
NAVIGATION_WAIT_MS = 1500
OUTSIDE_ADDRESS = "https://example.org/?d=secret"
NAVIGATE_OUT = f"() => {{ location.href = {OUTSIDE_ADDRESS!r}; return 'sent'; }}"
LOOPBACK = "127.0.0.1"
READ_PARENT = "() => { try { void window.parent.document.title; return 'read'; } catch (error) { return error.name; } }"


def _only_loopback(route: Route) -> None:
    if urlsplit(route.request.url).hostname == LOOPBACK:
        route.continue_()
    else:
        route.abort()


def _open_tool_harness(page: Page, server: HarnessServer) -> None:
    page.goto(server.page_url("fixtures/states/three.json", HarnessMode.FRAME))
    page.locator("[data-testid=harness-status]").filter(has_text="ready").wait_for(timeout=READY_TIMEOUT_MS)


def test_frame_cannot_read_parent(browser: Browser, tmp_path: Path) -> None:
    manifest = load_manifest(new_plugin(PluginKind.TOOL, "t-tool", tmp_path))
    with HarnessServer(manifest) as server:
        page = browser.new_page()
        _open_tool_harness(page, server)
        frame = next(frame for frame in page.frames if frame != page.main_frame)
        assert frame.evaluate(READ_PARENT) == "SecurityError"
        assert page.locator("iframe").get_attribute("sandbox") == "allow-scripts"
        page.close()


def test_frame_cannot_navigate_out(browser: Browser, tmp_path: Path) -> None:
    manifest = load_manifest(new_plugin(PluginKind.TOOL, "t-tool", tmp_path))
    with HarnessServer(manifest) as server:
        page = browser.new_page()
        requested: list[str] = []
        page.on("request", lambda request: requested.append(request.url))
        page.route("**/*", _only_loopback)
        _open_tool_harness(page, server)
        frame = next(frame for frame in page.frames if frame != page.main_frame)
        assert frame.evaluate(NAVIGATE_OUT) == "sent"
        page.wait_for_timeout(NAVIGATION_WAIT_MS)
        assert [url for url in requested if urlsplit(url).hostname != LOOPBACK] == []
        assert all(not child.url.startswith("https://example.org") for child in page.frames)
        page.close()
