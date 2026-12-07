import json
from pathlib import Path

from organon.kit.manifest import PluginKind
from organon.kit.new import new_plugin
from organon.kit.report import CheckStatus, Report
from organon.kit.runner import run_checks


def status_of(report: Report, check_id: str) -> CheckStatus:
    return next(check.status for check in report.checks if check.id == check_id)


def first_fixture(folder: Path, group: str) -> Path:
    return sorted((folder / "fixtures" / group).glob("*.json"))[0]


def test_templates_report_grade_and_checks_passed(tmp_path: Path) -> None:
    item = run_checks(new_plugin(PluginKind.ITEM_TYPE, "t-item", tmp_path))
    tool = run_checks(new_plugin(PluginKind.TOOL, "t-tool", tmp_path))
    assert status_of(item, "grade.fixtures_match") == CheckStatus.PASSED
    assert status_of(tool, "checks.fixtures_match") == CheckStatus.PASSED


def test_wrong_expected_score_fails_grade_check(tmp_path: Path) -> None:
    folder = new_plugin(PluginKind.ITEM_TYPE, "t-item", tmp_path)
    path = first_fixture(folder, "grade")
    fixture = json.loads(path.read_text(encoding="utf-8"))
    path.write_text(json.dumps(fixture | {"expected_score": 1 - fixture["expected_score"]}), encoding="utf-8")
    assert status_of(run_checks(folder), "grade.fixtures_match") == CheckStatus.FAILED


def test_expected_feedback_must_be_in_feedback(tmp_path: Path) -> None:
    folder = new_plugin(PluginKind.ITEM_TYPE, "t-item", tmp_path)
    path = first_fixture(folder, "grade")
    fixture = json.loads(path.read_text(encoding="utf-8"))
    path.write_text(json.dumps(fixture | {"expected_feedback": "no such text"}), encoding="utf-8")
    assert status_of(run_checks(folder), "grade.fixtures_match") == CheckStatus.FAILED


def test_wrong_expected_check_fails_checks_check(tmp_path: Path) -> None:
    folder = new_plugin(PluginKind.TOOL, "t-tool", tmp_path)
    path = first_fixture(folder, "checks")
    fixture = json.loads(path.read_text(encoding="utf-8"))
    path.write_text(json.dumps(fixture | {"expected": not fixture["expected"]}), encoding="utf-8")
    assert status_of(run_checks(folder), "checks.fixtures_match") == CheckStatus.FAILED


def test_unknown_check_name_fails(tmp_path: Path) -> None:
    folder = new_plugin(PluginKind.TOOL, "t-tool", tmp_path)
    path = first_fixture(folder, "checks")
    fixture = json.loads(path.read_text(encoding="utf-8"))
    path.write_text(json.dumps(fixture | {"check": "nope"}), encoding="utf-8")
    assert status_of(run_checks(folder), "checks.fixtures_match") == CheckStatus.FAILED


def test_missing_fixtures_fail(tmp_path: Path) -> None:
    folder = new_plugin(PluginKind.ITEM_TYPE, "t-item", tmp_path)
    for path in (folder / "fixtures" / "grade").glob("*.json"):
        path.unlink()
    assert status_of(run_checks(folder), "grade.fixtures_match") == CheckStatus.FAILED


def test_numeric_recipe_is_skipped_until_its_step(tmp_path: Path) -> None:
    folder = new_plugin(PluginKind.ITEM_TYPE, "t-item", tmp_path)
    manifest_path = folder / "plugin.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["kind_fields"]["grade"] = {"recipe": "numeric"}
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    assert status_of(run_checks(folder), "grade.fixtures_match") == CheckStatus.SKIPPED
