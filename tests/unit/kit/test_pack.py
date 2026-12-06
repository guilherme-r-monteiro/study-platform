import hashlib
import json
import zipfile
from pathlib import Path

from typer.testing import CliRunner

from organon.cli import app
from organon.kit.pack import pack_plugin
from kit_helpers import copy_template, read_json, write_json

RUNNER = CliRunner()


def test_same_folder_gives_same_bytes(tmp_path: Path) -> None:
    folder = copy_template("tool", tmp_path)
    first = pack_plugin(folder, tmp_path / "one")
    second = pack_plugin(folder, tmp_path / "two")
    assert first.sha256 == second.sha256
    assert first.archive.read_bytes() == second.archive.read_bytes()
    assert hashlib.sha256(first.archive.read_bytes()).hexdigest() == first.sha256
    assert first.archive.name == f"t-tool-1.0.0-{first.sha256[:12]}.zip"


def test_archive_has_no_report_and_sorted_names(tmp_path: Path) -> None:
    folder = copy_template("tool", tmp_path)
    (folder / "check-report.json").write_text("{}", encoding="utf-8")
    names = zipfile.ZipFile(pack_plugin(folder, tmp_path / "out").archive).namelist()
    assert "check-report.json" not in names
    assert names == sorted(names)
    assert "plugin.json" in names


def test_pack_command_prints_hash_and_stops_on_failure(tmp_path: Path) -> None:
    folder = copy_template("tool", tmp_path)
    result = RUNNER.invoke(app, ["plugin", "pack", str(folder), "--out", str(tmp_path / "out")])
    assert result.exit_code == 0, result.output
    printed = json.loads(result.stdout)
    assert Path(printed["archive"]).exists()
    write_json(folder / "plugin.json", {**read_json(folder / "plugin.json"), "license": "NOT-A-LICENSE"})
    failed = RUNNER.invoke(app, ["plugin", "pack", str(folder), "--out", str(tmp_path / "bad")])
    assert failed.exit_code == 1
    assert not (tmp_path / "bad").exists()
