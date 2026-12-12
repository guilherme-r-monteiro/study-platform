from collections.abc import Iterator
from pathlib import Path

import numpy as np
import pytest

from organon import clock
from organon.corpus import embedding
from organon.corpus.embedding import EmbedKind
from organon.settings import Settings
from testes.apoio import embed_falso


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


def fake_embed(texts: list[str], kind: EmbedKind) -> list[np.ndarray]:
    return [vector / (np.linalg.norm(vector) or 1.0) for vector in embed_falso(texts)]


@pytest.fixture(autouse=True)
def fake_embedder(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(embedding, "embed", fake_embed)


@pytest.fixture(autouse=True)
def fake_speech_engine(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ORGANON_SPEECH_ENGINE", "fake")
