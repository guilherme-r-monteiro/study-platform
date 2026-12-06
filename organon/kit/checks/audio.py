from dataclasses import dataclass
from pathlib import Path

from pydantic import JsonValue

from organon.errors import OrganonError
from organon.kit.checks.worker import open_worker
from organon.kit.files import FixtureUnreadable, fixture_files, read_object
from organon.kit.manifest import Manifest
from organon.kit.report import CheckResult, check_result
from organon.plugins.worker_process import WorkerProcess

AUDIO_TIMEOUT_S = 60.0
ERROR_TIME_TOLERANCE_S = 0.2


@dataclass(frozen=True)
class ErrorSpan:
    start_s: float
    end_s: float


def fixtures_match(manifest: Manifest) -> CheckResult:
    recordings = fixture_files(manifest.folder / manifest.text("fixtures") / "recordings", "*.wav")
    if not recordings:
        return check_result("audio.fixtures_match", ["no fixture recording in fixtures/recordings"])
    worker = open_worker(manifest)
    problems = [problem for recording in recordings for problem in _recording_problems(worker, recording)]
    worker.close()
    return check_result("audio.fixtures_match", problems)


def run(manifest: Manifest) -> list[CheckResult]:
    return [fixtures_match(manifest)]


def _recording_problems(worker: WorkerProcess, recording: Path) -> list[str]:
    try:
        fixture = read_object(recording.with_suffix(".json"))
        result = worker.call(
            "audio_grade",
            {"recording_path": str(recording.resolve()), "reference": fixture.get("reference")},
            AUDIO_TIMEOUT_S,
        )
    except FixtureUnreadable as error:
        return [f"{recording.name}: fixture: {error}"]
    except OrganonError as error:
        return [f"{recording.name}: audio_grade: {error.message}"]
    return _score_problems(recording.name, fixture, result) + _error_problems(recording.name, fixture, result)


def _score_problems(name: str, fixture: dict[str, JsonValue], result: dict[str, JsonValue]) -> list[str]:
    score, expected, tolerance = result.get("score"), fixture.get("expected_score"), fixture.get("tolerance")
    if not (isinstance(score, int | float) and isinstance(expected, int | float) and isinstance(tolerance, int | float)):
        return [f"{name}: score {score!r}, expected score {expected!r} and tolerance {tolerance!r} must be numbers"]
    if abs(score - expected) > tolerance:
        return [f"{name}: score {score} is not within {tolerance} of {expected}"]
    return []


def _error_problems(name: str, fixture: dict[str, JsonValue], result: dict[str, JsonValue]) -> list[str]:
    actual = _spans(result.get("errors"))
    expected = _spans(fixture.get("expected_errors"))
    if actual is None or expected is None:
        return [f"{name}: errors and expected_errors must be lists with start_s and end_s"]
    if len(actual) != len(expected):
        return [f"{name}: {len(actual)} errors, expected {len(expected)}"]
    return [
        f"{name}: error {index + 1} is {got.start_s}..{got.end_s} s, expected {want.start_s}..{want.end_s} s within {ERROR_TIME_TOLERANCE_S} s"
        for index, (got, want) in enumerate(zip(actual, expected, strict=True))
        if abs(got.start_s - want.start_s) > ERROR_TIME_TOLERANCE_S or abs(got.end_s - want.end_s) > ERROR_TIME_TOLERANCE_S
    ]


def _spans(value: JsonValue) -> list[ErrorSpan] | None:
    if not isinstance(value, list):
        return None
    spans = [span for span in (_span(entry) for entry in value) if span is not None]
    return sorted(spans, key=lambda span: span.start_s) if len(spans) == len(value) else None


def _span(entry: JsonValue) -> ErrorSpan | None:
    if not isinstance(entry, dict):
        return None
    start, end = entry.get("start_s"), entry.get("end_s")
    if isinstance(start, int | float) and isinstance(end, int | float):
        return ErrorSpan(float(start), float(end))
    return None
