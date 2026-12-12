from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from organon.api.app import create_app
from organon.jobs.runner import JobRunner
from organon.settings import Settings


@pytest.fixture
def client(test_settings: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(test_settings)) as running:
        yield running


@pytest.fixture
def no_wakeups(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(JobRunner, "wake_queued", lambda self: None)
