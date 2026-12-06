import wave
from pathlib import Path

from organon.kit.report import CheckStatus
from organon.kit.runner import run_checks
from kit_helpers import status_of, write_json

SAMPLE_RATE = 8000
SHORT_SECONDS = 0.2


def _write_silence(path: Path, seconds: float) -> None:
    with wave.open(str(path), "wb") as recording:
        recording.setnchannels(1)
        recording.setsampwidth(1)
        recording.setframerate(SAMPLE_RATE)
        recording.writeframes(bytes([128]) * int(SAMPLE_RATE * seconds))


def _add_short_fixture(folder: Path, error_start_s: float) -> None:
    recordings = folder / "fixtures" / "recordings"
    _write_silence(recordings / "short.wav", SHORT_SECONDS)
    error = {"start_s": error_start_s, "end_s": error_start_s + SHORT_SECONDS, "label": "length"}
    fixture = {"reference": {"kind": "text", "text": "a"}, "expected_score": 0.0, "tolerance": 0.001, "expected_errors": [error]}
    write_json(recordings / "short.json", fixture)


def test_template_fixture_passes(audio_grader: Path) -> None:
    assert status_of(run_checks(audio_grader), "audio.fixtures_match") == CheckStatus.PASSED


def test_error_times_within_tolerance(audio_grader: Path) -> None:
    _add_short_fixture(audio_grader, 0.0)
    assert status_of(run_checks(audio_grader), "audio.fixtures_match") == CheckStatus.PASSED
    _add_short_fixture(audio_grader, 0.3)
    assert status_of(run_checks(audio_grader), "audio.fixtures_match") == CheckStatus.FAILED
