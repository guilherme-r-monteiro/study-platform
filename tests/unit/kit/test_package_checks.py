from pathlib import Path

from organon.kit.report import CheckStatus
from organon.kit.runner import run_checks
from kit_helpers import failed_ids, read_json, status_of, write_json

PACKAGE_CHECKS = ["package.manifest_valid", "package.contract_supported", "package.files_exist", "package.license_spdx"]


def _set_field(folder: Path, field: str, value: str) -> None:
    manifest = read_json(folder / "plugin.json")
    write_json(folder / "plugin.json", {**manifest, field: value})


def test_bad_license_fails_named_check(item_type: Path) -> None:
    _set_field(item_type, "license", "NOT-A-LICENSE")
    report = run_checks(item_type)
    assert status_of(report, "package.license_spdx") == CheckStatus.FAILED
    assert [status_of(report, check_id) for check_id in PACKAGE_CHECKS[:3]] == [CheckStatus.PASSED] * 3
    assert failed_ids(report) == ["package.license_spdx"]
    assert report.passed is False


def test_missing_schema_file_fails(item_type: Path) -> None:
    schema_path = read_json(item_type / "plugin.json")["schemas"]["body"]
    (item_type / schema_path).unlink()
    assert status_of(run_checks(item_type), "package.files_exist") == CheckStatus.FAILED


def test_path_outside_folder_fails(item_type: Path) -> None:
    (item_type.parent / "x.html").write_text("<p>x</p>", encoding="utf-8")
    _set_field(item_type, "frame", "../x.html")
    assert status_of(run_checks(item_type), "package.files_exist") == CheckStatus.FAILED


def test_unknown_contract_major_fails(item_type: Path) -> None:
    _set_field(item_type, "contract", "item-type@9")
    assert status_of(run_checks(item_type), "package.contract_supported") == CheckStatus.FAILED


def test_unreadable_manifest_fails_manifest_check(item_type: Path) -> None:
    (item_type / "plugin.json").write_text("{not json", encoding="utf-8")
    assert failed_ids(run_checks(item_type)) == ["package.manifest_valid"]
