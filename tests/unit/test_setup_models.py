import hashlib
from pathlib import Path

import pytest

from organon import setup_models
from organon.plugins.services import available_services
from organon.setup_models import ModelCheckFailed, ModelSpec, download_all, verify_all

CONTENT = {"config.json": b"{}", "model.bin": b"weights"}
SPEC = ModelSpec(
    name="faster-whisper-small",
    repository="owner/model",
    revision="abc",
    files={name: hashlib.sha256(body).hexdigest() for name, body in CONTENT.items()},
)


@pytest.fixture
def downloads(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    asked: list[str] = []

    def fetch(url: str, target: Path) -> None:
        asked.append(url)
        target.write_bytes(CONTENT[url.rsplit("/", 1)[1]])

    monkeypatch.setattr(setup_models, "MODELS", [SPEC])
    monkeypatch.setattr(setup_models, "_fetch", fetch)
    monkeypatch.setattr(setup_models, "docling_installed", lambda: False)
    return asked


def test_download_once_then_verify(home: Path, downloads: list[str]) -> None:
    assert download_all(home) == download_all(home) == [SPEC.name]
    assert downloads == [f"https://huggingface.co/owner/model/resolve/abc/{name}" for name in CONTENT]
    assert verify_all(home) == [SPEC.name]


def test_hash_mismatch_fails(home: Path, downloads: list[str]) -> None:
    download_all(home)
    (home / "models" / SPEC.name / "model.bin").write_bytes(b"changed")
    with pytest.raises(ModelCheckFailed) as raised:
        verify_all(home)
    assert "model.bin" in raised.value.message


def test_whisper_service_follows_the_model(home: Path, downloads: list[str]) -> None:
    assert "whisper-model" not in available_services()
    download_all(home)
    assert "whisper-model" in available_services()


def test_docling_manifest_is_written_once_and_checked(
    home: Path, downloads: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    fetched: list[bool] = []

    def fetch(folder: Path, force: bool) -> None:
        fetched.append(force)
        (folder / "repo" / ".cache").mkdir(parents=True, exist_ok=True)
        (folder / "repo" / ".cache" / "lock").write_text(str(len(fetched)))
        (folder / "repo" / "weights").write_bytes(b"docling")

    monkeypatch.setattr(setup_models, "docling_installed", lambda: True)
    monkeypatch.setattr(setup_models, "_fetch_docling", fetch)
    assert download_all(home) == download_all(home) == verify_all(home) == [SPEC.name, "docling"]
    assert fetched == [False]
    (home / "models" / "docling" / "repo" / "weights").write_bytes(b"changed")
    with pytest.raises(ModelCheckFailed):
        verify_all(home)
    download_all(home)
    assert fetched == [False, True]
    assert verify_all(home) == [SPEC.name, "docling"]
