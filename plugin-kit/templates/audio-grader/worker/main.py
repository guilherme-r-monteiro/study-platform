import sys
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from organon_worker import register

MIN_SECONDS = 0.5
MAX_SECONDS = 30.0
FULL_SCORE = 1.0
NO_SCORE = 0.0


def _duration_s(path: str) -> float:
    with wave.open(path, "rb") as recording:
        return recording.getnframes() / recording.getframerate()


def AUDIO_GRADE(params: dict) -> dict:
    duration = _duration_s(str(params["recording_path"]))
    if MIN_SECONDS <= duration <= MAX_SECONDS:
        return {"score": FULL_SCORE, "errors": []}
    error = {
        "start_s": 0.0,
        "end_s": round(duration, 3),
        "label": "length",
        "message": f"The recording is {duration:.2f} s long. Record from {MIN_SECONDS} s to {MAX_SECONDS} s.",
    }
    return {"score": NO_SCORE, "errors": [error]}


register("audio_grade", AUDIO_GRADE)
