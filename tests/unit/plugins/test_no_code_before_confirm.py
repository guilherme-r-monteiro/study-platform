import json
from pathlib import Path

import pytest

from organon.errors import OrganonError
from organon.kit.manifest import PluginKind
from organon.plugins.index_file import PluginState
from organon.plugins.install import install


def _marking(script: Path, marker: Path) -> None:
    original = script.read_text(encoding="utf-8") if script.exists() else ""
    script.write_text(f"open({str(marker)!r}, 'w').close()\n{original}", encoding="utf-8")


def _set_manifest(folder: Path, **changes: str | None) -> None:
    path = folder / "plugin.json"
    manifest = json.loads(path.read_text(encoding="utf-8")) | changes
    path.write_text(json.dumps({key: value for key, value in manifest.items() if value is not None}), encoding="utf-8")


def test_install_starts_no_worker(home: Path, tmp_path: Path, make_plugin) -> None:
    source = make_plugin(PluginKind.INGESTOR, "quiet")
    _marking(source / "worker" / "main.py", tmp_path / "ran")
    entry = install(source, home)
    assert entry.state == PluginState.AWAITING_CONFIRMATION
    assert [check.group for check in entry.report.checks] == ["package"] * 4
    assert not (tmp_path / "ran").exists()


def test_rejected_install_starts_no_worker(home: Path, tmp_path: Path, make_plugin) -> None:
    source = make_plugin(PluginKind.INGESTOR, "refused", license="NOT-A-LICENSE")
    _marking(source / "worker" / "main.py", tmp_path / "ran")
    with pytest.raises(OrganonError):
        install(source, home)
    assert not (tmp_path / "ran").exists()


def test_ingestor_without_worker_field_starts_nothing(home: Path, tmp_path: Path, make_plugin) -> None:
    source = make_plugin(PluginKind.INGESTOR, "no-field")
    _set_manifest(source, worker=None)
    _marking(source / "__main__.py", tmp_path / "ran")
    with pytest.raises(OrganonError) as caught:
        install(source, home)
    assert caught.value.code == "plugin_check_failed"
    assert not (tmp_path / "ran").exists()


@pytest.mark.parametrize("shape", ["absolute", "parent", "absolute-inside"])
def test_outside_worker_path_is_rejected(home: Path, tmp_path: Path, make_plugin, shape: str) -> None:
    source = make_plugin(PluginKind.INGESTOR, "outside")
    outside = tmp_path / "outside.py"
    _marking(outside, tmp_path / "ran")
    worker = {"absolute": str(outside), "parent": "../" * 12 + str(outside).lstrip("/")}
    worker["absolute-inside"] = str(source / "worker" / "main.py")
    _set_manifest(source, worker=worker[shape])
    with pytest.raises(OrganonError) as caught:
        install(source, home)
    assert "package.files_exist" in [entry.field for entry in caught.value.entries()]
    assert not (tmp_path / "ran").exists()
