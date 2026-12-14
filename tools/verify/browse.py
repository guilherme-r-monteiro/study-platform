#!/usr/bin/env python3
import argparse
import json
import os
import sys
import threading
import time
from dataclasses import dataclass, field
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

import apiseq
from playwright.sync_api import Browser, BrowserContext, Page, Playwright, expect, sync_playwright

ACTION_TIMEOUT_MS = 5000
GOTO_TIMEOUT_MS = 30000
MIN_TOUCH_TARGET_PX = 44
ALLOWED_HOST = "127.0.0.1"
NON_NETWORK_SCHEMES = ("data", "blob", "about", "file")
DEFAULT_PROFILES = "desktop,phone360,pixel7,iphone14"
AXE_FAILING_IMPACTS = ("serious", "critical")
AXE_PATH = Path(__file__).resolve().parent / "vendor" / "axe.min.js"
INTERACTIVE_SELECTOR = "a, button, input, select, textarea, [role=button], summary"
PHONE_CPU_SLOWDOWN = 4
PHONE_LATENCY_MS = 150
PHONE_DOWN_BYTES_PER_S = 1_600_000 / 8
PHONE_UP_BYTES_PER_S = 750_000 / 8
FAKE_MIC_ARGS = ("--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream")
EXIT_FAILED = 1
FRAME_ENGINE = "internal:control"
PAGE_TEXT_CHARS = 1500
PAGE_TEXT_SCRIPT = f"document.body ? document.body.innerText.slice(0, {PAGE_TEXT_CHARS}) : ''"
EXIT_USAGE = 2

TOUCH_TARGET_SCRIPT = """
(args) => {
  const visible = (el) => {
    const box = el.getBoundingClientRect();
    const style = getComputedStyle(el);
    return box.width > 0 && box.height > 0 && style.visibility !== 'hidden' && style.display !== 'none'
      && !(el.tagName === 'INPUT' && el.type === 'hidden');
  };
  return Array.from(document.querySelectorAll(args.selector)).filter(visible).map((el) => {
    const box = el.getBoundingClientRect();
    return { tag: el.tagName.toLowerCase(), id: el.id, text: (el.textContent || '').trim().slice(0, 30), width: box.width, height: box.height };
  }).filter((item) => item.width < args.minimum || item.height < args.minimum);
}
"""

AXE_SCRIPT = """
() => axe.run().then((result) => result.violations.map((v) => ({ id: v.id, impact: v.impact, nodes: v.nodes.length })))
"""


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format, *args) -> None:
        return


class ActionFailed(Exception):
    pass


@dataclass(frozen=True)
class Profile:
    name: str
    browser: str
    touch: bool


PROFILE_TABLE = {
    "desktop": Profile("desktop", "chromium", False),
    "phone360": Profile("phone360", "chromium", True),
    "pixel7": Profile("pixel7", "chromium", True),
    "iphone14": Profile("iphone14", "webkit", True),
}


def context_options(playwright: Playwright, profile: Profile, fake_mic: bool) -> dict:
    if profile.name == "desktop":
        options = {"viewport": {"width": 1280, "height": 800}}
    elif profile.name == "phone360":
        options = {"viewport": {"width": 360, "height": 740}, "device_scale_factor": 3, "is_mobile": True, "has_touch": True}
    elif profile.name == "pixel7":
        options = dict(playwright.devices["Pixel 7"])
    else:
        options = dict(playwright.devices["iPhone 14"])
    if fake_mic:
        options["permissions"] = ["microphone"]
    return options


def split_at_last(value: str, action: str) -> tuple[str, str]:
    left, separator, right = value.rpartition("=")
    if not separator:
        raise ActionFailed(f"{action} needs <value>=<value>")
    return left, right


def split_at_first_outside(value: str, action: str) -> tuple[str, str]:
    depth = 0
    quote = ""
    for index, character in enumerate(value):
        if quote:
            quote = "" if character == quote else quote
        elif character in "\"'":
            quote = character
        elif character == "[":
            depth += 1
        elif character == "]":
            depth -= 1
        elif character == "=" and depth == 0 and not value[:index].endswith(FRAME_ENGINE):
            return value[:index], value[index + 1 :]
    raise ActionFailed(f"{action} needs <value>=<value>")


def canonical(value: object) -> str:
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    if isinstance(value, list):
        return "[" + ",".join(canonical(item) for item in value) + "]"
    if isinstance(value, dict):
        return "{" + ",".join(f"{json.dumps(key)}:{canonical(item)}" for key, item in sorted(value.items())) + "}"
    return json.dumps(value)


@dataclass
class Session:
    profile: Profile
    context: BrowserContext
    page: Page
    evidence_folder: Path
    port: str
    request_urls: list[str] = field(default_factory=list)
    console_errors: list[str] = field(default_factory=list)
    scope: object = None
    goto_started: float | None = None
    last_api: object = None
    static_server: object = None
    static_root: object = None

    def __post_init__(self) -> None:
        self.scope = self.page
        self.context.on("request", lambda request: self.request_urls.append(request.url))
        self.context.on("page", self.watch_console)
        self.watch_console(self.page)

    def watch_console(self, page: Page) -> None:
        page.on("console", self.record_console)

    def record_console(self, message) -> None:
        if message.type == "error":
            self.console_errors.append(message.text)

    def local_page_url(self, file_url: str) -> str:
        path = Path(unquote(urlparse(file_url).path)).resolve()
        root = Path.cwd().resolve()
        if root not in path.parents:
            root = path.parent
        if self.static_server is None or self.static_root != root:
            self.stop_static_server()
            handler = partial(QuietHandler, directory=str(root))
            self.static_server = ThreadingHTTPServer((ALLOWED_HOST, 0), handler)
            self.static_root = root
            threading.Thread(target=self.static_server.serve_forever, daemon=True).start()
        port = self.static_server.server_address[1]
        return f"http://{ALLOWED_HOST}:{port}/{path.relative_to(root).as_posix()}"

    def stop_static_server(self) -> None:
        if self.static_server is not None:
            self.static_server.shutdown()
            self.static_server.server_close()
            self.static_server = None

    def locator(self, selector: str):
        return self.scope.locator(selector)

    def api_base(self) -> str:
        return f"http://{ALLOWED_HOST}:{self.port}/api/v1"

    def run(self, action: str) -> None:
        name, _, value = action.partition(":")
        handler = ACTIONS.get(name) or ACTIONS.get(f"{name}:{value}")
        if handler is None:
            raise ActionFailed(f"unknown action '{action}'")
        handler(self, value)


def do_goto(session: Session, value: str) -> None:
    if value.startswith(("file://", "http://", "https://")):
        url = session.local_page_url(value) if value.startswith("file://") else value
    else:
        if not session.port:
            raise ActionFailed("ORGANON_PORT is not set")
        url = f"http://{ALLOWED_HOST}:{session.port}{value}"
    session.goto_started = time.monotonic()
    response = session.page.goto(url, timeout=GOTO_TIMEOUT_MS)
    session.scope = session.page
    if response is not None and response.status != 200:
        raise ActionFailed(f"goto {url} gave status {response.status}")


def do_click(session: Session, value: str) -> None:
    session.locator(value).click(timeout=ACTION_TIMEOUT_MS)


def do_tap(session: Session, value: str) -> None:
    target = session.locator(value)
    if session.profile.touch:
        target.tap(timeout=ACTION_TIMEOUT_MS)
    else:
        target.click(timeout=ACTION_TIMEOUT_MS)


def do_fill(session: Session, value: str) -> None:
    selector, text = split_at_first_outside(value, "fill")
    session.locator(selector).fill(text, timeout=ACTION_TIMEOUT_MS)


def do_press(session: Session, value: str) -> None:
    session.page.keyboard.press(value)


def do_upload(session: Session, value: str) -> None:
    selector, path = split_at_first_outside(value, "upload")
    if not Path(path).exists():
        raise ActionFailed(f"file not found: {path}")
    session.locator(selector).set_input_files(path, timeout=ACTION_TIMEOUT_MS)


def do_expect_visible(session: Session, value: str) -> None:
    expect(session.locator(value).first).to_be_visible(timeout=ACTION_TIMEOUT_MS)


def do_expect_visible_within(session: Session, value: str) -> None:
    selector, milliseconds = split_at_last(value, "expect-visible-within")
    if session.goto_started is None:
        raise ActionFailed("expect-visible-within needs an earlier goto")
    elapsed_ms = (time.monotonic() - session.goto_started) * 1000
    remaining = int(milliseconds) - elapsed_ms
    if remaining <= 0:
        raise ActionFailed(f"{milliseconds} ms had passed since goto before the check began")
    expect(session.locator(selector).first).to_be_visible(timeout=remaining)


def do_expect_hidden(session: Session, value: str) -> None:
    expect(session.locator(value).first).to_be_hidden(timeout=ACTION_TIMEOUT_MS)


def do_expect_text(session: Session, value: str) -> None:
    selector, text = split_at_first_outside(value, "expect-text")
    expect(session.locator(selector)).to_contain_text(text, timeout=ACTION_TIMEOUT_MS)


def do_expect_count(session: Session, value: str) -> None:
    selector, count = split_at_last(value, "expect-count")
    expect(session.locator(selector)).to_have_count(int(count), timeout=ACTION_TIMEOUT_MS)


def do_eval(session: Session, value: str) -> None:
    expression, expected = split_at_last(value, "eval")
    actual = session.scope.evaluate(expression)
    if canonical(actual) != canonical(json.loads(expected)):
        raise ActionFailed(f"{expression} gave {json.dumps(actual)}, expected {expected}")


def do_wait_ms(session: Session, value: str) -> None:
    session.page.wait_for_timeout(int(value))


def do_shot(session: Session, value: str) -> None:
    target = session.evidence_folder / f"{value}-{session.profile.name}.png"
    session.page.screenshot(path=str(target), full_page=True)


def do_fits_width(session: Session, value: str) -> None:
    sizes = session.scope.evaluate("({scroll: document.documentElement.scrollWidth, inner: window.innerWidth})")
    device_width = session.page.viewport_size["width"]
    limit = min(sizes["inner"], device_width)
    if sizes["scroll"] > limit:
        raise ActionFailed(f"scrollWidth {sizes['scroll']} is wider than {limit} (innerWidth {sizes['inner']}, device {device_width})")


def do_touch_targets(session: Session, value: str) -> None:
    if not session.profile.touch:
        return
    small = session.scope.evaluate(TOUCH_TARGET_SCRIPT, {"selector": INTERACTIVE_SELECTOR, "minimum": MIN_TOUCH_TARGET_PX})
    if small:
        raise ActionFailed(f"{len(small)} targets under {MIN_TOUCH_TARGET_PX} px: {json.dumps(small[:10])}")


def axe_loaded(session: Session) -> bool:
    return session.scope.evaluate("typeof axe !== 'undefined'")


def load_axe(session: Session) -> None:
    if axe_loaded(session):
        return
    source = AXE_PATH.read_text(encoding="utf-8")
    session.scope.add_script_tag(content=source)
    if not axe_loaded(session):
        session.scope.evaluate(source)
    if not axe_loaded(session):
        raise ActionFailed("axe-core could not be injected")


def do_axe(session: Session, value: str) -> None:
    load_axe(session)
    violations = session.scope.evaluate(AXE_SCRIPT)
    serious = [item for item in violations if item["impact"] in AXE_FAILING_IMPACTS]
    if serious:
        raise ActionFailed(f"axe violations: {json.dumps(serious)}")


def is_external(url: str) -> bool:
    parsed = urlparse(url)
    return parsed.scheme not in NON_NETWORK_SCHEMES and parsed.hostname != ALLOWED_HOST


def do_no_external(session: Session, value: str) -> None:
    external = sorted({url for url in session.request_urls if is_external(url)})
    if external:
        raise ActionFailed(f"external requests: {json.dumps(external[:10])}")


def do_console_clean(session: Session, value: str) -> None:
    if session.console_errors:
        raise ActionFailed(f"console errors: {json.dumps(session.console_errors[:10])}")


def do_offline(state: bool):
    def handler(session: Session, value: str) -> None:
        session.context.set_offline(state)

    return handler


def do_throttle_phone(session: Session, value: str) -> None:
    if session.profile.browser != "chromium":
        print(f"skipped throttle:phone on {session.profile.name} (WebKit)")
        return
    cdp = session.context.new_cdp_session(session.page)
    cdp.send("Emulation.setCPUThrottlingRate", {"rate": PHONE_CPU_SLOWDOWN})
    cdp.send("Network.enable")
    cdp.send(
        "Network.emulateNetworkConditions",
        {"offline": False, "latency": PHONE_LATENCY_MS, "downloadThroughput": PHONE_DOWN_BYTES_PER_S,
         "uploadThroughput": PHONE_UP_BYTES_PER_S},
    )


def do_frame(session: Session, value: str) -> None:
    if value == "main":
        session.scope = session.page
        return
    handle = session.scope.wait_for_selector(value, state="attached", timeout=ACTION_TIMEOUT_MS)
    frame = handle.content_frame()
    if frame is None:
        raise ActionFailed(f"{value} is not a frame")
    session.scope = frame


def do_api(session: Session, value: str) -> None:
    operation, body = split_at_first_outside(value, "api")
    status, text = apiseq.post(f"{session.api_base()}/{operation}", json.loads(body))
    if status != 200:
        raise ActionFailed(f"api {operation} gave status {status}: {text}")
    session.last_api = text


def do_expect_api(session: Session, value: str) -> None:
    if session.last_api is None:
        raise ActionFailed("expect-api needs an earlier api action")
    if not apiseq.jq_is_true(value, session.last_api):
        raise ActionFailed(f"'{value}' is not true on {session.last_api}")


ACTIONS = {
    "goto": do_goto, "click": do_click, "tap": do_tap, "fill": do_fill, "press": do_press, "upload": do_upload,
    "expect-visible": do_expect_visible, "expect-visible-within": do_expect_visible_within,
    "expect-hidden": do_expect_hidden, "expect-text": do_expect_text, "expect-count": do_expect_count,
    "eval": do_eval, "wait-ms": do_wait_ms, "shot": do_shot,
    "check:fits-width": do_fits_width, "check:touch-targets": do_touch_targets, "check:axe": do_axe,
    "check:no-external": do_no_external, "check:console-clean": do_console_clean,
    "offline:on": do_offline(True), "offline:off": do_offline(False), "throttle:phone": do_throttle_phone,
    "frame": do_frame, "api": do_api, "expect-api": do_expect_api,
}


def page_text(session: Session) -> str:
    try:
        return session.page.evaluate(PAGE_TEXT_SCRIPT)
    except Exception as failure:
        return f"page text not read: {failure}"


def run_actions(session: Session, actions: list[str]) -> list[dict]:
    log = []
    for action in actions:
        started = time.monotonic()
        entry = {"action": action, "profile": session.profile.name, "result": "pass", "message": ""}
        try:
            session.run(action)
        except Exception as failure:
            entry.update(result="fail", message=str(failure).strip().splitlines()[0] if str(failure).strip() else repr(failure))
        entry["seconds"] = round(time.monotonic() - started, 2)
        if entry["result"] == "fail":
            entry["page_text"] = page_text(session)
        log.append(entry)
        print(f"[{session.profile.name}] {entry['result']} {action}" + (f" -- {entry['message']}" if entry["message"] else ""))
        if entry["result"] == "fail":
            break
    return log


def launch(playwright: Playwright, profile: Profile, fake_mic: Path | None) -> Browser:
    if profile.browser == "webkit":
        return playwright.webkit.launch()
    args = list(FAKE_MIC_ARGS) + [f"--use-file-for-fake-audio-capture={fake_mic}"] if fake_mic else []
    return playwright.chromium.launch(args=args)


def run_profile(playwright: Playwright, profile: Profile, actions: list[str], fake_mic: Path | None, folder: Path, port: str) -> list[dict]:
    browser = launch(playwright, profile, fake_mic)
    try:
        context = browser.new_context(**context_options(playwright, profile, fake_mic is not None))
        context.set_default_timeout(ACTION_TIMEOUT_MS)
        session = Session(profile, context, context.new_page(), folder, port)
        return run_actions(session, actions)
    finally:
        browser.close()


def parse_profiles(text: str) -> list[Profile]:
    names = [name.strip() for name in text.split(",") if name.strip()]
    unknown = [name for name in names if name not in PROFILE_TABLE]
    if unknown or not names:
        raise SystemExit(f"browse.py: unknown profiles {unknown}; use {','.join(PROFILE_TABLE)}")
    return [PROFILE_TABLE[name] for name in names]


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run browser actions on device profiles.")
    parser.add_argument("--val", required=True)
    parser.add_argument("--profiles", default=os.environ.get("VAL_PROFILES", DEFAULT_PROFILES))
    parser.add_argument("--fake-mic", type=Path)
    parser.add_argument("--do", action="append", required=True, dest="actions")
    return parser.parse_args()


def main() -> int:
    arguments = parse_arguments()
    evidence = os.environ.get("EVIDENCE")
    if not evidence:
        print("browse.py: EVIDENCE is not set", file=sys.stderr)
        return EXIT_USAGE
    profiles = parse_profiles(arguments.profiles)
    if arguments.fake_mic and any(profile.browser != "chromium" for profile in profiles):
        print("browse.py: --fake-mic works on Chromium profiles only; pass --profiles desktop,phone360,pixel7", file=sys.stderr)
        return EXIT_USAGE
    if arguments.fake_mic and not arguments.fake_mic.exists():
        print(f"browse.py: fake microphone file not found: {arguments.fake_mic}", file=sys.stderr)
        return EXIT_USAGE
    folder = Path(evidence) / arguments.val
    folder.mkdir(parents=True, exist_ok=True)
    port = os.environ.get("ORGANON_PORT", "")
    log: list[dict] = []
    with sync_playwright() as playwright:
        for profile in profiles:
            log.extend(run_profile(playwright, profile, arguments.actions, arguments.fake_mic, folder, port))
    (folder / "browse.json").write_text(json.dumps(log, indent=2) + "\n")
    return EXIT_FAILED if any(entry["result"] == "fail" for entry in log) else 0


if __name__ == "__main__":
    sys.exit(main())
