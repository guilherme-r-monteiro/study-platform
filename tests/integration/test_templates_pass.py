import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from organon.cli import app
from organon.kit import KIT_ROOT, TEMPLATES_DIR
from organon.kit.manifest import PluginKind

RUNNER = CliRunner()
WORKER_TEMPLATES = ["ingestor", "audio-grader"]


@pytest.mark.parametrize("kind", [kind.value for kind in PluginKind])
def test_each_template_has_no_failed_check(kind: str, tmp_path: Path) -> None:
    made = RUNNER.invoke(app, ["plugin", "new", "--kind", kind, "--id", f"t-{kind}", "--dest", str(tmp_path)])
    assert made.exit_code == 0, made.output
    report_path = tmp_path / "report.json"
    checked = RUNNER.invoke(app, ["plugin", "check", str(tmp_path / f"t-{kind}"), "--report", str(report_path)])
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert checked.exit_code == 0, checked.output
    assert report["passed"] is True
    assert [check for check in report["checks"] if check["status"] == "failed"] == []
    assert json.loads(checked.stdout) == report


@pytest.mark.parametrize("kind", WORKER_TEMPLATES)
def test_worker_lib_copy_matches_kit_lib(kind: str) -> None:
    lib = (KIT_ROOT / "lib" / "organon_worker.py").read_bytes()
    assert (TEMPLATES_DIR / kind / "worker" / "organon_worker.py").read_bytes() == lib


def test_check_does_not_import_the_server() -> None:
    sources = (Path(__file__).resolve().parents[2] / "organon" / "kit").rglob("*.py")
    assert not any("organon.api" in source.read_text(encoding="utf-8") for source in sources)
