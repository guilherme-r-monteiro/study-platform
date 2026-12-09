import io
from collections.abc import Iterator
from pathlib import Path

import pytest
from PIL import Image, ImageChops, ImageStat
from playwright.sync_api import Browser, Page, Playwright

REVIEW_SCREEN = (
    Path(__file__).resolve().parents[2] / "docs" / "design" / "screens" / "review.html"
)
FLIP = ".flip"
SHOW_ANSWER = ".flip-front .flip-show"
TURN_MS = 1500
CLOSER_FACTOR = 0.25
PROFILES = {
    "desktop": ("chromium", {"viewport": {"width": 1280, "height": 800}}),
    "phone360": (
        "chromium",
        {
            "viewport": {"width": 360, "height": 740},
            "is_mobile": True,
            "has_touch": True,
            "device_scale_factor": 3,
        },
    ),
    "pixel7": ("chromium", "Pixel 7"),
    "iphone14": ("webkit", "iPhone 14"),
}
FLAT = ".flip-inner, .flip-face { transform: none !important; transition: none !important; }"
HIDE_FRONT = (
    ".flip-front { visibility: hidden !important; }"
    " .flip-back { visibility: visible !important; }"
)
HIDE_BACK = (
    ".flip-back { visibility: hidden !important; }"
    " .flip-front { visibility: visible !important; }"
)
MIRROR_FRONT = ".flip-front { transform: scaleX(-1) !important; }"
MIRROR_BACK = ".flip-back { transform: scaleX(-1) !important; }"


@pytest.fixture(scope="module")
def browsers(playwright_instance: Playwright) -> Iterator[dict[str, Browser]]:
    launched = {
        "chromium": playwright_instance.chromium.launch(),
        "webkit": playwright_instance.webkit.launch(),
    }
    yield launched
    for browser in launched.values():
        browser.close()


def _options(
    playwright_instance: Playwright, device: str | dict[str, object]
) -> dict[str, object]:
    return (
        dict(playwright_instance.devices[device]) if isinstance(device, str) else device
    )


def _shot(page: Page) -> Image.Image:
    return Image.open(
        io.BytesIO(page.locator(FLIP).screenshot(animations="disabled"))
    ).convert("RGB")


def _reference(page: Page, *styles: str) -> Image.Image:
    page.reload()
    for style in styles:
        page.add_style_tag(content=style)
    return _shot(page)


def _distance(first: Image.Image, second: Image.Image) -> float:
    if first.size != second.size:
        return float("inf")
    return sum(ImageStat.Stat(ImageChops.difference(first, second)).mean)


def _assert_shows(
    actual: Image.Image, right: Image.Image, wrong: Image.Image, label: str
) -> None:
    gap = _distance(right, wrong)
    assert gap > 0, label
    assert _distance(actual, right) <= CLOSER_FACTOR * gap, label


@pytest.mark.parametrize("profile", PROFILES)
def test_front_first_and_no_mirrored_face(
    profile: str, browsers: dict[str, Browser], playwright_instance: Playwright
) -> None:
    engine, device = PROFILES[profile]
    context = browsers[engine].new_context(**_options(playwright_instance, device))
    try:
        page = context.new_page()
        page.goto(REVIEW_SCREEN.as_uri())
        front = _shot(page)
        page.locator(SHOW_ANSWER).click()
        page.mouse.move(0, 0)
        page.wait_for_timeout(TURN_MS)
        back = _shot(page)
        front_ok = _reference(page, FLAT, HIDE_BACK)
        front_wrong = _reference(page, FLAT, HIDE_FRONT, MIRROR_BACK)
        back_ok = _reference(page, FLAT, HIDE_FRONT)
        back_wrong = _reference(page, FLAT, HIDE_BACK, MIRROR_FRONT)
    finally:
        context.close()

    _assert_shows(front, front_ok, front_wrong, f"{profile}: front")
    _assert_shows(back, back_ok, back_wrong, f"{profile}: back")
