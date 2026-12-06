from collections.abc import Iterator
from pathlib import Path

import pytest

from organon import clock
from organon.settings import Settings


@pytest.fixture(autouse=True)
def real_clock() -> Iterator[None]:
    clock.reset()
    yield
    clock.reset()


@pytest.fixture
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    data_home = tmp_path / "home"
    monkeypatch.setenv("ORGANON_HOME", str(data_home))
    monkeypatch.delenv("ORGANON_TEST_MODE", raising=False)
    return data_home


@pytest.fixture
def settings(home: Path) -> Settings:
    return Settings(home=home, test_mode=False)


@pytest.fixture
def test_settings(home: Path) -> Settings:
    return Settings(home=home, test_mode=True)
