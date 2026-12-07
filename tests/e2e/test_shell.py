from pathlib import Path

import pytest
from playwright.sync_api import BrowserContext, Page, expect

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
ROUTES = {
    "today": "today",
    "read/u1": "read",
    "listen": "listen",
    "watch/u1": "watch",
    "review": "review",
    "recall/u1": "recall",
    "write/u1": "write",
    "item/i1": "item",
    "practice": "practice",
    "progress": "progress",
    "history/item/i1": "history",
    "history/unit/u1": "history",
    "plan": "plan",
    "corpus": "corpus",
    "source/i1": "source",
    "paths": "paths",
    "paths/plugins": "plugins",
}
FILLED_SECTIONS = {"plugins"}
PHONE_BAR_ITEMS = ["today", "review", "practice", "progress"]
PHONE_SHEET_ITEMS = ["listen", "plan", "corpus", "paths"]
OFFLINE_BANNER = "[data-testid=offline-banner]"
FITS_WIDTH_SCRIPT = "document.documentElement.scrollWidth <= window.innerWidth"
DEVICE_KIND_SCRIPT = "import('/js/state.js').then((state) => state.deviceKind())"
API_ERROR_SCRIPT = """
import('/js/api.js').then((api) =>
  api.call('create_subject', {}).then(
    () => null,
    (error) => ({ status: error.status, errors: error.errors }),
  )
)
"""


def _open(page: Page, base_url: str, route: str) -> None:
    page.goto(f"{base_url}/#/{route}")
    page.wait_for_selector("main[data-section]")


def test_tokens_file_equals_design_tokens() -> None:
    served = REPOSITORY_ROOT / "organon" / "web" / "static" / "css" / "tokens.css"
    design = REPOSITORY_ROOT / "docs" / "design" / "tokens.css"
    assert served.read_bytes() == design.read_bytes()


@pytest.mark.parametrize(("route", "section"), ROUTES.items())
def test_each_route_renders_its_section(computer_page: Page, base_url: str, route: str, section: str) -> None:
    _open(computer_page, base_url, route)
    expect(computer_page.locator("main[data-section]")).to_have_attribute("data-section", section)
    if section not in FILLED_SECTIONS:
        expect(computer_page.locator(f"[data-testid=empty-{section}]")).to_be_visible()


def test_unknown_hash_goes_to_today(computer_page: Page, base_url: str) -> None:
    _open(computer_page, base_url, "nothing")
    expect(computer_page.locator("main[data-section]")).to_have_attribute("data-section", "today")
    assert computer_page.url.endswith("#/today")


def test_missing_parameter_links_to_corpus(computer_page: Page, base_url: str) -> None:
    _open(computer_page, base_url, "read/")
    expect(computer_page.locator("main[data-section=read] a[href='#/corpus']")).to_be_visible()


def test_offline_banner_follows_the_network(computer_page: Page, computer_context: BrowserContext, base_url: str) -> None:
    _open(computer_page, base_url, "today")
    expect(computer_page.locator(OFFLINE_BANNER)).to_be_hidden()
    computer_context.set_offline(True)
    expect(computer_page.locator(OFFLINE_BANNER)).to_be_visible()
    computer_context.set_offline(False)
    expect(computer_page.locator(OFFLINE_BANNER)).to_be_hidden()


def test_phone_bar_and_more_sheet(phone_page: Page, base_url: str) -> None:
    _open(phone_page, base_url, "today")
    bar_items = phone_page.locator("[data-testid=nav] > a[data-nav]")
    expect(bar_items).to_have_count(len(PHONE_BAR_ITEMS))
    expect(phone_page.locator("[data-testid=nav-more]")).to_be_visible()
    expect(phone_page.locator("#more-sheet")).to_have_count(0)
    phone_page.tap("[data-testid=nav-more]")
    for name in PHONE_SHEET_ITEMS:
        expect(phone_page.locator(f"#more-sheet [data-nav={name}]")).to_be_visible()


def test_computer_navigation_has_eight_items(computer_page: Page, base_url: str) -> None:
    _open(computer_page, base_url, "today")
    expect(computer_page.locator("[data-testid=nav] a[data-nav]")).to_have_count(len(PHONE_BAR_ITEMS + PHONE_SHEET_ITEMS))


@pytest.mark.parametrize("route", ROUTES)
def test_each_page_fits_360(phone_page: Page, base_url: str, route: str) -> None:
    _open(phone_page, base_url, route)
    assert phone_page.evaluate(FITS_WIDTH_SCRIPT)


def test_device_kind(phone_page: Page, computer_page: Page, base_url: str) -> None:
    _open(phone_page, base_url, "today")
    _open(computer_page, base_url, "today")
    assert phone_page.evaluate(DEVICE_KIND_SCRIPT) == "phone"
    assert computer_page.evaluate(DEVICE_KIND_SCRIPT) == "computer"


def test_api_error_has_errors_list(computer_page: Page, base_url: str) -> None:
    _open(computer_page, base_url, "today")
    failure = computer_page.evaluate(API_ERROR_SCRIPT)
    assert failure["status"] == 422
    assert failure["errors"]


def test_topbar_shows_on_phone_and_hides_on_computer(phone_page: Page, computer_page: Page, base_url: str) -> None:
    _open(phone_page, base_url, "today")
    _open(computer_page, base_url, "today")
    expect(phone_page.locator("[data-testid=topbar]")).to_be_visible()
    expect(phone_page.locator("[data-testid=topbar]")).to_contain_text("Organon")
    expect(computer_page.locator("[data-testid=topbar]")).to_be_hidden()


def test_topbar_menu_opens_the_more_sheet(phone_page: Page, base_url: str) -> None:
    _open(phone_page, base_url, "today")
    phone_page.tap("[data-testid=topbar-menu]")
    expect(phone_page.locator("#more-sheet")).to_be_visible()
