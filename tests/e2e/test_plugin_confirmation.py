from pathlib import Path

import httpx
from playwright.sync_api import Page, expect

from organon.kit.manifest import PluginKind
from organon.kit.new import new_plugin

PLUGIN = "e2e-reader-1.0.0"


def test_confirm_button_changes_state(computer_page: Page, base_url: str, tmp_path: Path) -> None:
    source = new_plugin(PluginKind.INGESTOR, "e2e-reader", tmp_path)
    httpx.post(f"{base_url}/api/v1/install_plugin", json={"source_path": str(source)}, timeout=60).raise_for_status()
    computer_page.goto(f"{base_url}/#/paths/plugins")
    expect(computer_page.locator(f'[data-testid="plugin-card-{PLUGIN}"]')).to_be_visible()
    expect(computer_page.locator(f'[data-testid="plugin-id-{PLUGIN}"]')).to_have_text("Plugin id: e2e-reader")
    computer_page.locator(f'[data-testid="confirm-{PLUGIN}"]').click()
    expect(computer_page.locator(f'[data-testid="plugin-state-{PLUGIN}"]')).to_have_text("confirmed")
