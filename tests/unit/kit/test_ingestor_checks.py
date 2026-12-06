from pathlib import Path

from organon.kit.report import CheckStatus
from organon.kit.runner import run_checks
from kit_helpers import read_json, status_of, write_json

PARENT_UNIT_STUB = """

_original_ingest = INGEST


def INGEST_ROOT(params):
    lines = _original_ingest(params)
    root = next(line["ref"] for line in lines if line["kind"] == "unit" and line["parent_ref"] is None)
    return [dict(line, unit_ref=root) if line["kind"] == "passage" else line for line in lines]


register("ingest", INGEST_ROOT)
"""


def test_passage_with_parent_unit_fails(ingestor: Path) -> None:
    worker = ingestor / "worker" / "main.py"
    worker.write_text(worker.read_text(encoding="utf-8") + PARENT_UNIT_STUB, encoding="utf-8")
    report = run_checks(ingestor)
    assert status_of(report, "ingestor.passage_in_leaf") == CheckStatus.FAILED
    assert status_of(report, "ingestor.output_valid") == CheckStatus.PASSED


def test_expected_tree_matches(ingestor: Path) -> None:
    report = run_checks(ingestor)
    assert status_of(report, "ingestor.fixtures_match") == CheckStatus.PASSED
    assert status_of(report, "ingestor.passage_in_leaf") == CheckStatus.PASSED
    assert status_of(report, "ingestor.output_valid") == CheckStatus.PASSED


def test_wrong_leaf_count_fails(ingestor: Path) -> None:
    expected_path = sorted((ingestor / "fixtures" / "expected").glob("*.json"))[0]
    expected = read_json(expected_path)
    write_json(expected_path, {**expected, "leaf_count": 99})
    assert status_of(run_checks(ingestor), "ingestor.fixtures_match") == CheckStatus.FAILED
