from pathlib import Path

from typer.testing import CliRunner

from organon.cli import app
from kit_helpers import read_json

RUNNER = CliRunner()


def test_copies_template_and_sets_id(tmp_path: Path) -> None:
    args = ["plugin", "new", "--kind", "tool", "--id", "my-tool", "--dest", str(tmp_path)]
    first = RUNNER.invoke(app, args)
    assert first.exit_code == 0, first.output
    manifest_path = tmp_path / "my-tool" / "plugin.json"
    assert read_json(manifest_path)["id"] == "my-tool"
    before = manifest_path.read_bytes()
    second = RUNNER.invoke(app, args)
    assert second.exit_code == 2
    assert manifest_path.read_bytes() == before


def test_unknown_kind_is_refused(tmp_path: Path) -> None:
    result = RUNNER.invoke(app, ["plugin", "new", "--kind", "widget", "--id", "w", "--dest", str(tmp_path)])
    assert result.exit_code == 2
    assert not (tmp_path / "w").exists()
