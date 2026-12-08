from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

import httpx
import pytest
from playwright.sync_api import Locator, Page, expect

from tests.e2e.test_corpus_section import corpus_url  # noqa: F401
from tests.integration.session_seeds import Seeded, seed_path_items, seed_session

API_TIMEOUT_SECONDS = 60
CURRENT_VIEW = ".item-view:not([hidden])"
READY_FRAME = f"{CURRENT_VIEW} [data-testid=item-frame][data-ready=true]"


@dataclass(frozen=True)
class Study:
    url: str
    client: httpx.Client
    seeded: Seeded

    def call(self, op: str, body: dict[str, Any]) -> Any:
        response = self.client.post(f"/api/v1/{op}", json=body)
        assert response.status_code == 200, response.text
        return response.json()


@pytest.fixture
def study(corpus_url: str) -> Iterator[Study]:  # noqa: F811
    with httpx.Client(base_url=corpus_url, timeout=API_TIMEOUT_SECONDS) as client:
        yield Study(corpus_url, client, seed_session(client))


@pytest.fixture
def study_items(corpus_url: str) -> Iterator[Study]:  # noqa: F811
    with httpx.Client(base_url=corpus_url, timeout=API_TIMEOUT_SECONDS) as client:
        yield Study(corpus_url, client, seed_path_items(client))


def current_view(page: Page) -> Locator:
    return page.locator(CURRENT_VIEW)


def wait_ready(page: Page) -> None:
    expect(page.locator(READY_FRAME)).to_be_visible()


def current_frame(page: Page) -> Any:
    return page.locator(READY_FRAME).content_frame


def rate_current(page: Page, rating: int) -> None:
    wait_ready(page)
    page.get_by_test_id("show-answer").click()
    page.get_by_test_id(f"rate-{rating}").click()
    expect(page.get_by_test_id("feedback")).to_be_visible()
