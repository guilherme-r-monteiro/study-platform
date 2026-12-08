import functools
import hashlib
import os
import socket
import subprocess
import sys
import threading
import time
from collections.abc import Iterator
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import httpx
import pytest
from playwright.sync_api import Page, Route, expect

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "corpus"
QUIJOTE = FIXTURES / "es-quijote.md"
SERVE_COMMAND = "from organon.cli import app; app()"
WAIT_SECONDS = 60
POLL_SECONDS = 0.1
LEAF_MIN_WORDS = 50
DEEP_LEVELS = 7
LONG_TITLE = "Unit title that must wrap " + "w" * 80
FITS_WIDTH_SCRIPT = "document.documentElement.scrollWidth <= window.innerWidth"
OPEN_ALL_SCRIPT = (
    "document.querySelectorAll('details').forEach((node) => (node.open = true))"
)


def _free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def _wait_for(ready: Any) -> Any:
    deadline = time.monotonic() + WAIT_SECONDS
    while time.monotonic() < deadline:
        value = ready()
        if value:
            return value
        time.sleep(POLL_SECONDS)
    raise TimeoutError("condition was not met in time")


def _is_healthy(url: str) -> bool:
    try:
        return httpx.get(f"{url}/api/v1/health", timeout=1).status_code == 200
    except httpx.HTTPError:
        return False


@pytest.fixture
def corpus_url(tmp_path: Path) -> Iterator[str]:
    port = _free_port()
    environment = {
        **os.environ,
        "ORGANON_HOME": str(tmp_path / "home"),
        "ORGANON_TEST_MODE": "1",
    }
    process = subprocess.Popen(
        [sys.executable, "-c", SERVE_COMMAND, "serve", "--port", str(port)],
        env=environment,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    url = f"http://127.0.0.1:{port}"
    try:
        _wait_for(lambda: _is_healthy(url))
        yield url
    finally:
        process.terminate()
        process.wait(timeout=WAIT_SECONDS)


@pytest.fixture
def file_server() -> Iterator[str]:
    handler = functools.partial(SimpleHTTPRequestHandler, directory=str(FIXTURES))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()
    server.server_close()


def _call(url: str, op: str, body: dict[str, Any]) -> Any:
    response = httpx.post(f"{url}/api/v1/{op}", json=body, timeout=WAIT_SECONDS)
    response.raise_for_status()
    return response.json()


def _new_subject(url: str) -> str:
    subject_id = _call(url, "create_subject", {"title": "Spanish", "language": "es"})[
        "subject_id"
    ]
    _call(
        url,
        "update_corpus_params",
        {"subject_id": subject_id, "leaf_min_words": LEAF_MIN_WORDS},
    )
    return subject_id


def _add_source(server: str, subject_id: str, title: str, **origin: str) -> str:
    body = {
        "subject_id": subject_id,
        "type": "text",
        "language": "es",
        "title": title,
        **origin,
    }
    answer = _call(server, "add_source", body)

    def finished() -> bool:
        return _call(server, "get_job", {"job_id": answer["job_id"]})["state"] == "done"

    _wait_for(finished)
    return answer["source_id"]


def _leaf_count(units: list[dict[str, Any]]) -> int:
    return sum(
        _leaf_count(unit["children"]) if unit["children"] else 1 for unit in units
    )


def _deep_unit(level: int) -> dict[str, Any]:
    is_leaf = level == DEEP_LEVELS
    return {
        "unit_id": f"u{level}",
        "title": LONG_TITLE,
        "minutes": 1.5,
        "locator_start": {"start_s": 0},
        "children": [] if is_leaf else [_deep_unit(level + 1)],
    }


def _open_corpus(page: Page, url: str) -> None:
    page.goto(f"{url}/#/corpus")


def test_empty_state_without_subject(computer_page: Page, corpus_url: str) -> None:
    _open_corpus(computer_page, corpus_url)

    expect(computer_page.locator("[data-testid=empty-corpus]")).to_contain_text(
        "No subject yet. Ask the agent to add sources."
    )


def test_source_with_origin_and_tree(computer_page: Page, corpus_url: str) -> None:
    subject_id = _new_subject(corpus_url)
    source_id = _add_source(corpus_url, subject_id, "Quijote", file_path=str(QUIJOTE))
    listed = _call(corpus_url, "list_sources", {"subject_id": subject_id})["sources"][0]
    outline = _call(
        corpus_url, "get_outline", {"subject_id": subject_id, "source_id": source_id}
    )
    digest = hashlib.sha256(QUIJOTE.read_bytes()).hexdigest()

    _open_corpus(computer_page, corpus_url)

    source = computer_page.locator("[data-testid=source]")
    expect(source).to_have_count(1)
    expect(source).to_have_attribute("data-source-id", source_id)
    expect(source.locator("h2")).to_have_text("Quijote")
    origin = source.locator("[data-testid=source-origin]")
    expect(origin).to_contain_text(str(QUIJOTE))
    expect(origin.locator("time")).to_have_attribute("datetime", listed["entered_at"])
    expect(origin.locator("time")).to_contain_text(listed["entered_at"][:4])
    expect(origin.locator(f'[title="{digest}"]')).to_have_text(digest[:12])
    expect(origin).to_contain_text("KB")
    expect(source.locator("[data-testid=ingest-state]")).to_have_text("done")
    expect(source.locator("[data-testid=unit-leaf]")).to_have_count(
        _leaf_count(outline["units"])
    )
    expect(source.locator('a[href^="#/watch/"]')).to_have_count(0)


def test_url_origin_is_a_link(
    computer_page: Page, corpus_url: str, file_server: str
) -> None:
    address = f"{file_server}/es-quijote.md"
    _add_source(corpus_url, _new_subject(corpus_url), "Quijote", url=address)

    _open_corpus(computer_page, corpus_url)

    link = computer_page.locator(f'[data-testid=source-origin] a[href="{address}"]')
    expect(link).to_have_count(1)
    expect(link).to_have_attribute("rel", "noopener")


def test_text_is_not_html(computer_page: Page, corpus_url: str, tmp_path: Path) -> None:
    markdown = tmp_path / "markup.md"
    markdown.write_text(
        "# <b>x</b>\n\n" + "word " * LEAF_MIN_WORDS + "\n", encoding="utf-8"
    )
    _add_source(
        corpus_url, _new_subject(corpus_url), "<b>x</b>", file_path=str(markdown)
    )

    _open_corpus(computer_page, corpus_url)

    source = computer_page.locator("[data-testid=source]")
    expect(source.locator("h2")).to_have_text("<b>x</b>")
    expect(source.locator("[data-testid=unit-leaf]").first).to_contain_text("<b>x</b>")
    expect(source.locator("b")).to_have_count(0)


def test_fits_360_with_deep_tree(phone_page: Page, corpus_url: str) -> None:
    _add_source(
        corpus_url, _new_subject(corpus_url), LONG_TITLE, file_path=str(QUIJOTE)
    )

    def deep_outline(route: Route) -> None:
        route.fulfill(json={"units": [_deep_unit(1)]})

    phone_page.route("**/api/v1/get_outline", deep_outline)
    _open_corpus(phone_page, corpus_url)
    expect(phone_page.locator("[data-testid=unit-leaf]")).to_have_count(1)
    phone_page.evaluate(OPEN_ALL_SCRIPT)

    expect(
        phone_page.locator('[data-testid=unit-leaf] a[href="#/watch/u7"]')
    ).to_be_visible()
    expect(
        phone_page.locator('[data-testid=unit-leaf] a[href="#/read/u7"]')
    ).to_be_visible()
    assert phone_page.evaluate(FITS_WIDTH_SCRIPT)
