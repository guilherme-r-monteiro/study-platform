import json
from pathlib import Path

import pytest

from organon.store import registry_file
from organon.store.registry_file import ActivePath, RegistryFile, SubjectEntry


def entry(subject_id: str) -> SubjectEntry:
    return SubjectEntry(subject_id=subject_id, title="Spanish", language="es")


def test_add_and_activate(tmp_path: Path) -> None:
    registry = RegistryFile(tmp_path)
    assert registry.subjects() == []
    assert registry.active() is None
    registry.add_subject(entry("s-00000001"))
    registry.set_active("s-00000001", "p-1")
    assert registry.subjects() == [entry("s-00000001")]
    assert registry.active() == ActivePath(subject_id="s-00000001", path_id="p-1")


def test_atomic_write_keeps_old_file_on_crash(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    registry = RegistryFile(tmp_path)
    registry.add_subject(entry("s-00000001"))

    def crash(src: str, dst: str) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(registry_file.os, "replace", crash)
    with pytest.raises(OSError):
        registry.add_subject(entry("s-00000002"))
    stored = json.loads((tmp_path / "registry.json").read_text())
    assert [s["subject_id"] for s in stored["subjects"]] == ["s-00000001"]
    assert registry.subjects() == [entry("s-00000001")]
    assert [p.name for p in tmp_path.iterdir()] == ["registry.json"]
