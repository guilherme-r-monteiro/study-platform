from pathlib import Path

from playwright.sync_api import Browser

from organon.kit.harness_server import HarnessMode, HarnessServer
from organon.kit.manifest import PluginKind, load_manifest
from organon.kit.new import new_plugin

READY_TIMEOUT_MS = 10000
READ_PARENT = "() => { try { void window.parent.document.title; return 'read'; } catch (error) { return error.name; } }"


def test_frame_cannot_read_parent(browser: Browser, tmp_path: Path) -> None:
    manifest = load_manifest(new_plugin(PluginKind.TOOL, "t-tool", tmp_path))
    with HarnessServer(manifest) as server:
        page = browser.new_page()
        page.goto(server.page_url("fixtures/states/three.json", HarnessMode.FRAME))
        page.locator("[data-testid=harness-status]").filter(has_text="ready").wait_for(timeout=READY_TIMEOUT_MS)
        frame = next(frame for frame in page.frames if frame != page.main_frame)
        assert frame.evaluate(READ_PARENT) == "SecurityError"
        assert page.locator("iframe").get_attribute("sandbox") == "allow-scripts"
        page.close()
