from playwright.sync_api import BrowserContext, Page, expect

from tests.e2e.api_stub import ApiStub

BEAT_MS = 30000
SLICE_MS = 10000
SLICES = 9
HIDDEN_SCRIPT = "Object.defineProperty(document, 'visibilityState', {value: 'hidden', configurable: true})"
PLAYING_AUDIO_SCRIPT = """
const audio = document.createElement('audio');
Object.defineProperty(audio, 'paused', {value: false});
document.body.append(audio);
"""


def _open(page: Page, base_url: str) -> ApiStub:
    stub = ApiStub(page, {})
    page.clock.install()
    page.goto(f"{base_url}/#/plan")
    expect(page.locator("body")).to_have_attribute("data-beats", "0")
    return stub


def _run_slices(page: Page, act: bool) -> None:
    for _ in range(SLICES):
        if act:
            page.mouse.click(5, 5)
        page.clock.run_for(SLICE_MS)


def _beats(page: Page) -> int:
    return int(page.locator("body").get_attribute("data-beats") or "0")


def test_acts_send_beats_each_30s(computer_page: Page, base_url: str) -> None:
    stub = _open(computer_page, base_url)

    _run_slices(computer_page, act=True)

    assert _beats(computer_page) == 3
    assert [body["kind"] for body in stub.bodies("post_activity")] == ["input"] * 3
    assert all(body["subject_id"] == "s1" for body in stub.bodies("post_activity"))


def test_no_beat_without_act(computer_page: Page, base_url: str) -> None:
    stub = _open(computer_page, base_url)

    _run_slices(computer_page, act=False)

    assert _beats(computer_page) == 0
    assert stub.bodies("post_activity") == []


def test_hidden_page_sends_nothing(computer_context: BrowserContext, base_url: str) -> None:
    page = computer_context.new_page()
    page.add_init_script(HIDDEN_SCRIPT)
    stub = _open(page, base_url)

    _run_slices(page, act=True)

    assert _beats(page) == 0
    assert stub.bodies("post_activity") == []


def test_playback_counts(computer_page: Page, base_url: str) -> None:
    stub = _open(computer_page, base_url)
    computer_page.evaluate(PLAYING_AUDIO_SCRIPT)

    _run_slices(computer_page, act=False)

    assert _beats(computer_page) == 3
    assert {body["kind"] for body in stub.bodies("post_activity")} == {"playback"}
