import mimetypes
import threading
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass, field
from enum import StrEnum
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from string import Template
from types import TracebackType
from typing import Self, TypeVar
from urllib.parse import parse_qs, unquote, urlencode, urlsplit

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import Page, Request, Route, ViewportSize, sync_playwright

from organon.kit import KIT_ROOT
from organon.kit.manifest import Manifest
from organon.plugins.files import (
    CSP_HEADER,
    HOST_PAGE_POLICY,
    guarded_script,
    is_code_runner,
    is_script,
    plugin_base_path,
    plugin_file,
    plugin_file_headers,
    plugin_media_type,
)

LOOPBACK_HOST = "127.0.0.1"
HARNESS_DIR = KIT_ROOT / "harness"
HARNESS_PAGE = HARNESS_DIR / "frame-host.html"
HARNESS_SCRIPT = HARNESS_DIR / "harness.js"
STATIC_JS_DIR = Path(__file__).resolve().parents[1] / "web" / "static" / "js"
HARNESS_PAGE_PATH = "/harness/frame-host.html"
HARNESS_SCRIPT_PATH = "/harness/harness.js"
STATIC_JS_PREFIX = "/js/"
HTML_TYPE = "text/html; charset=utf-8"
DEFAULT_TYPE = "application/octet-stream"
STATUS_OK = 200
STATUS_NOT_FOUND = 404
CHECK_VIEWPORT: ViewportSize = {"width": 1280, "height": 800}
STATUS_WAIT_MS = 10000
SETTLE_MS = 300
BLOCKED_MARKER = "organon-kit-blocked "
MISSING_EXECUTABLE = "Executable doesn't exist"
CHROMIUM_MISSING = "chromium not installed"
STATUS_SELECTOR = "[data-testid=harness-status]"
LOADING_STATUS = "loading"
CONSOLE_ERROR = "error"
VIOLATION_SCRIPT = (
    "document.addEventListener('securitypolicyviolation', (event) => "
    f"console.error({BLOCKED_MARKER!r} + event.blockedURI));"
)
STATUS_SCRIPT = f"() => document.querySelector({STATUS_SELECTOR!r}).textContent !== {LOADING_STATUS!r}"

Result = TypeVar("Result")


class HarnessMode(StrEnum):
    FRAME = "frame"
    RUN = "run"
    FEEDBACK = "feedback"


class ChromiumMissing(Exception):
    pass


@dataclass(frozen=True)
class HarnessPage:
    src: str
    fixture: str
    mode: HarnessMode
    kind: str
    contract: str
    title: str


@dataclass(frozen=True)
class HarnessResponse:
    status: int
    content_type: str
    body: bytes
    headers: dict[str, str] = field(default_factory=dict)


def harness_page(manifest: Manifest, base_path: str, fixture: str, mode: HarnessMode) -> HarnessPage:
    return HarnessPage(
        src=base_path + manifest.text("frame"),
        fixture=base_path + fixture if fixture else "",
        mode=mode,
        kind=manifest.text("kind"),
        contract=manifest.text("contract"),
        title=manifest.text("title") or manifest.text("id"),
    )


def render_harness(template: Path, page: HarnessPage) -> str:
    values = {name: escape(str(value), quote=True) for name, value in vars(page).items()}
    return Template(template.read_text(encoding="utf-8")).substitute(values)


def _file_response(path: Path, headers: dict[str, str]) -> HarnessResponse:
    content_type = mimetypes.guess_type(path.name)[0] or DEFAULT_TYPE
    return HarnessResponse(STATUS_OK, content_type, path.read_bytes(), headers)


def _plugin_response(path: Path, headers: dict[str, str]) -> HarnessResponse:
    media_type = plugin_media_type(path)
    if not is_script(media_type):
        return HarnessResponse(STATUS_OK, media_type, path.read_bytes(), headers)
    return HarnessResponse(STATUS_OK, f"{media_type}; charset=utf-8", guarded_script(path), headers)


def _not_found() -> HarnessResponse:
    return HarnessResponse(STATUS_NOT_FOUND, HTML_TYPE, b"not found")


def harness_response(manifest: Manifest, origin: str, raw_path: str) -> HarnessResponse:
    parts = urlsplit(raw_path)
    path = unquote(parts.path)
    base_path = plugin_base_path(manifest.text("id"), manifest.text("version"))
    if path == HARNESS_PAGE_PATH:
        query = parse_qs(parts.query)
        mode = HarnessMode(query.get("mode", [HarnessMode.FRAME.value])[0])
        page = harness_page(manifest, base_path, query.get("fixture", [""])[0], mode)
        body = render_harness(HARNESS_PAGE, page).encode("utf-8")
        return HarnessResponse(STATUS_OK, HTML_TYPE, body, {CSP_HEADER: HOST_PAGE_POLICY})
    if path == HARNESS_SCRIPT_PATH:
        return _file_response(HARNESS_SCRIPT, {})
    if path.startswith(STATIC_JS_PREFIX):
        static = plugin_file(STATIC_JS_DIR, path.removeprefix(STATIC_JS_PREFIX))
        return _file_response(static, {}) if static is not None else _not_found()
    target = plugin_file(manifest.folder, path.removeprefix(base_path)) if path.startswith(base_path) else None
    if target is None:
        return _not_found()
    return _plugin_response(target, plugin_file_headers(origin + base_path, is_code_runner(manifest.folder), versioned=True))


def _handler_class(manifest: Manifest, origin: Callable[[], str]) -> type[BaseHTTPRequestHandler]:
    class HarnessHandler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            response = harness_response(manifest, origin(), self.path)
            self.send_response(response.status)
            self.send_header("Content-Type", response.content_type)
            self.send_header("Content-Length", str(len(response.body)))
            for name, value in response.headers.items():
                self.send_header(name, value)
            self.end_headers()
            self.wfile.write(response.body)

        def log_message(self, format: str, *args: object) -> None:
            return

    return HarnessHandler


class HarnessServer:
    def __init__(self, manifest: Manifest) -> None:
        self.manifest = manifest
        self._server = ThreadingHTTPServer((LOOPBACK_HOST, 0), _handler_class(manifest, lambda: self.origin))
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

    @property
    def origin(self) -> str:
        return f"http://{LOOPBACK_HOST}:{self._server.server_address[1]}"

    @property
    def plugin_base(self) -> str:
        return self.origin + plugin_base_path(self.manifest.text("id"), self.manifest.text("version"))

    def page_url(self, fixture: str, mode: HarnessMode) -> str:
        return f"{self.origin}{HARNESS_PAGE_PATH}?{urlencode({'fixture': fixture, 'mode': mode.value})}"

    def __enter__(self) -> Self:
        self._thread.start()
        return self

    def __exit__(self, kind: type[BaseException] | None, error: BaseException | None, trace: TracebackType | None) -> None:
        self._server.shutdown()
        self._server.server_close()


@dataclass
class HarnessSession:
    server: HarnessServer
    page: Page
    blocked: list[str] = field(default_factory=list)
    outside: list[str] = field(default_factory=list)
    console_errors: list[str] = field(default_factory=list)

    def open(self, fixture: str, mode: HarnessMode = HarnessMode.FRAME) -> str:
        self.page.goto(self.server.page_url(fixture, mode))
        self.page.wait_for_function(STATUS_SCRIPT, timeout=STATUS_WAIT_MS)
        return self.status()

    def status(self) -> str:
        return self.page.locator(STATUS_SELECTOR).inner_text().strip()

    def frame_evaluate(self, expression: str) -> object:
        frame = next(frame for frame in self.page.frames if frame != self.page.main_frame)
        return frame.evaluate(expression)

    def evaluate(self, expression: str, argument: object = None) -> object:
        return self.page.evaluate(expression, argument)

    def settle(self) -> None:
        self.page.wait_for_timeout(SETTLE_MS)

    def leaks(self) -> list[str]:
        return sorted(set(self.blocked + self.outside))

    def record_route(self, route: Route) -> None:
        request = route.request
        if not request.url.startswith(f"{self.server.origin}/"):
            self.blocked.append(request.url)
            route.abort()
            return
        if _from_plugin_frame(request, self.page) and not request.url.startswith(self.server.plugin_base):
            self.outside.append(request.url)
        route.continue_()

    def record_console(self, kind: str, text: str) -> None:
        if text.startswith(BLOCKED_MARKER):
            self.blocked.append(text.removeprefix(BLOCKED_MARKER) or "blocked request")
        elif kind == CONSOLE_ERROR:
            self.console_errors.append(text)

    def diagnostics(self) -> str:
        return f"blocked: {sorted(set(self.blocked))}; console errors: {self.console_errors}"


def _from_plugin_frame(request: Request, page: Page) -> bool:
    try:
        return request.frame != page.main_frame
    except PlaywrightError:
        return True


def _launch_problem(error: PlaywrightError) -> str:
    return CHROMIUM_MISSING if MISSING_EXECUTABLE in str(error) else f"chromium did not start: {str(error).splitlines()[0]}"


@contextmanager
def harness_session(manifest: Manifest) -> Iterator[HarnessSession]:
    with HarnessServer(manifest) as server, sync_playwright() as playwright:
        try:
            browser = playwright.chromium.launch()
        except PlaywrightError as error:
            raise ChromiumMissing(_launch_problem(error)) from error
        try:
            context = browser.new_context(viewport=CHECK_VIEWPORT)
            context.add_init_script(VIOLATION_SCRIPT)
            page = context.new_page()
            session = HarnessSession(server, page)
            context.route("**/*", session.record_route)
            page.on("console", lambda message: session.record_console(message.type, message.text))
            page.on("pageerror", lambda error: session.record_console(CONSOLE_ERROR, str(error)))
            yield session
        finally:
            browser.close()


def in_own_thread(work: Callable[[], Result]) -> Result:
    with ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(work).result()

