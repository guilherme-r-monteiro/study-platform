import sqlite3
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from organon.api.app import create_app
from organon.settings import Settings
from tests.unit.study_seed import open_seeded


@pytest.fixture
def study_conn(tmp_path: Path) -> Iterator[sqlite3.Connection]:
    conn = open_seeded(tmp_path)
    yield conn
    conn.close()


@pytest.fixture
def client(test_settings: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(test_settings)) as running:
        yield running
