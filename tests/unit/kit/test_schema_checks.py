from pathlib import Path

from organon.kit.report import CheckStatus
from organon.kit.runner import run_checks
from kit_helpers import read_json, status_of, write_json


def test_fixture_body_against_schema(item_type: Path) -> None:
    body_path = sorted((item_type / "fixtures" / "bodies").glob("*.json"))[0]
    body = read_json(body_path)
    write_json(body_path, {key: value for key, value in body.items() if key != "prompt"})
    report = run_checks(item_type)
    assert status_of(report, "schemas.fixtures_valid") == CheckStatus.FAILED
    assert status_of(report, "schemas.valid_2020_12") == CheckStatus.PASSED


def test_invalid_schema_fails(item_type: Path) -> None:
    schema_path = item_type / read_json(item_type / "plugin.json")["schemas"]["answer"]
    write_json(schema_path, {"type": "not-a-type"})
    assert status_of(run_checks(item_type), "schemas.valid_2020_12") == CheckStatus.FAILED
