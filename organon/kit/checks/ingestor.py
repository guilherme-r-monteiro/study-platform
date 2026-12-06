import json
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from pydantic import JsonValue

from organon.errors import OrganonError
from organon.kit.checks.worker import open_worker
from organon.kit.files import FixtureUnreadable, contract_validator, fixture_files, read_object, schema_problems
from organon.kit.manifest import Manifest
from organon.kit.report import CheckResult, check_result
from organon.plugins.worker_process import WorkerProcess

INGEST_TIMEOUT_S = 60.0
OUTPUT_SCHEMA = "ingestor-output.schema.json"
EXPECTED_FIELDS = ("leaf_count", "leaf_titles", "passage_count")

Line = dict[str, JsonValue]


@dataclass(frozen=True)
class IngestRun:
    name: str
    expected: dict[str, JsonValue]
    lines: list[Line] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)


def leaf_units(lines: list[Line]) -> list[Line]:
    units = [line for line in lines if line.get("kind") == "unit"]
    parents = {unit.get("parent_ref") for unit in units}
    return [unit for unit in units if unit.get("ref") not in parents]


def passages(lines: list[Line]) -> list[Line]:
    return [line for line in lines if line.get("kind") == "passage"]


def fixtures_match(runs: list[IngestRun]) -> CheckResult:
    return check_result("ingestor.fixtures_match", _no_fixture(runs) + [problem for run in runs for problem in _match_problems(run)])


def output_valid(runs: list[IngestRun]) -> CheckResult:
    validator = contract_validator(OUTPUT_SCHEMA)
    problems = [
        problem
        for run in runs
        for index, line in enumerate(run.lines)
        for problem in schema_problems(validator, line, f"{run.name} line {index + 1}")
    ]
    return check_result("ingestor.output_valid", _no_fixture(runs) + [p for run in runs for p in run.problems] + problems)


def passage_in_leaf(runs: list[IngestRun]) -> CheckResult:
    problems = [problem for run in runs for problem in _leaf_problems(run)]
    return check_result("ingestor.passage_in_leaf", _no_fixture(runs) + [p for run in runs for p in run.problems] + problems)


def run(manifest: Manifest) -> list[CheckResult]:
    runs = _ingest_fixtures(manifest)
    return [fixtures_match(runs), output_valid(runs), passage_in_leaf(runs)]


def _no_fixture(runs: list[IngestRun]) -> list[str]:
    return [] if runs else ["no fixture file in fixtures/files"]


def _match_problems(run: IngestRun) -> list[str]:
    if run.problems:
        return run.problems
    leaves = leaf_units(run.lines)
    actual = {
        "leaf_count": len(leaves),
        "leaf_titles": [leaf.get("title") for leaf in leaves],
        "passage_count": len(passages(run.lines)),
    }
    return [
        f"{run.name}: {name} is {actual[name]!r}, expected {run.expected.get(name)!r}"
        for name in EXPECTED_FIELDS
        if actual[name] != run.expected.get(name)
    ]


def _leaf_problems(run: IngestRun) -> list[str]:
    leaf_refs = {leaf.get("ref") for leaf in leaf_units(run.lines)}
    return [
        f"{run.name}: passage {passage.get('ordinal')} is in unit {passage.get('unit_ref')!r}, which is not a leaf"
        for passage in passages(run.lines)
        if passage.get("unit_ref") not in leaf_refs
    ]


def _ingest_fixtures(manifest: Manifest) -> list[IngestRun]:
    fixtures_dir = manifest.folder / manifest.text("fixtures")
    files = fixture_files(fixtures_dir / "files", "*")
    if not files:
        return []
    worker = open_worker(manifest)
    with tempfile.TemporaryDirectory(prefix="organon-ingest-") as out_dir:
        runs = [_ingest_one(worker, path, fixtures_dir / "expected" / f"{path.name}.json", Path(out_dir)) for path in files]
    worker.close()
    return runs


def _ingest_one(worker: WorkerProcess, raw_path: Path, expected_path: Path, out_dir: Path) -> IngestRun:
    try:
        expected = read_object(expected_path)
    except FixtureUnreadable as error:
        return IngestRun(name=raw_path.name, expected={}, problems=[f"{raw_path.name}: expected file: {error}"])
    out_path = out_dir / f"{raw_path.name}.jsonl"
    params: dict[str, JsonValue] = {
        "raw_path": str(raw_path.resolve()),
        "source": {"title": raw_path.stem, "type": "text", "language": "und"},
        "params": {},
        "out_path": str(out_path),
    }
    try:
        worker.call("ingest", params, INGEST_TIMEOUT_S)
        lines, problems = _read_lines(raw_path.name, out_path)
    except OrganonError as error:
        return IngestRun(name=raw_path.name, expected=expected, problems=[f"{raw_path.name}: ingest: {error.message}"])
    return IngestRun(name=raw_path.name, expected=expected, lines=lines, problems=problems)


def _read_lines(name: str, out_path: Path) -> tuple[list[Line], list[str]]:
    if not out_path.exists():
        return [], [f"{name}: the worker wrote no output file"]
    lines: list[Line] = []
    problems: list[str] = []
    for number, raw in enumerate(out_path.read_text(encoding="utf-8").splitlines(), start=1):
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            problems.append(f"{name} line {number}: not JSON")
            continue
        if isinstance(parsed, dict):
            lines.append(parsed)
        else:
            problems.append(f"{name} line {number}: not a JSON object")
    return lines, problems
