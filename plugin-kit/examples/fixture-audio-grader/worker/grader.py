import os
import sys
from pathlib import Path

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
sys.path.insert(0, str(Path(__file__).resolve().parent))

import av
import numpy as np
from organon_worker import register

SAMPLE_RATE = 16000
WINDOW_S = 0.05
WINDOW_SAMPLES = round(SAMPLE_RATE * WINDOW_S)
SILENT_RMS = 0.01
FULL_SCALE = 32768.0
MIN_PAUSE_S = 1.0
TIME_STEP_S = 0.05
SCORE_DIGITS = 3
PAUSE_LABEL = "pause"


def decode_mono(path: str) -> np.ndarray:
    resampler = av.AudioResampler(format="s16", layout="mono", rate=SAMPLE_RATE)
    chunks: list[np.ndarray] = []
    with av.open(path) as container:
        for frame in container.decode(audio=0):
            chunks.extend(piece.to_ndarray().reshape(-1) for piece in resampler.resample(frame))
        chunks.extend(piece.to_ndarray().reshape(-1) for piece in resampler.resample(None))
    return np.concatenate(chunks) if chunks else np.zeros(0, dtype=np.int16)


def silent_windows(samples: np.ndarray) -> np.ndarray:
    count = len(samples) // WINDOW_SAMPLES
    windows = samples[: count * WINDOW_SAMPLES].astype(np.float64).reshape(count, WINDOW_SAMPLES) / FULL_SCALE
    return np.sqrt(np.mean(windows**2, axis=1)) < SILENT_RMS


def silent_runs(silent: np.ndarray) -> list[tuple[int, int]]:
    padded = np.concatenate(([False], silent, [False])).astype(np.int8)
    edges = np.flatnonzero(np.diff(padded))
    return [(int(start), int(end)) for start, end in zip(edges[::2], edges[1::2], strict=True)]


def snapped(seconds: float) -> float:
    return round(round(seconds / TIME_STEP_S) * TIME_STEP_S, 2)


def pause_error(start_window: int, end_window: int) -> dict:
    start_s, end_s = snapped(start_window * WINDOW_S), snapped(end_window * WINDOW_S)
    return {"label": PAUSE_LABEL, "message": f"Pause of {end_s - start_s:.1f} s", "start_s": start_s, "end_s": end_s}


def audio_grade(params: dict) -> dict:
    samples = decode_mono(str(params["recording_path"]))
    duration_s = len(samples) / SAMPLE_RATE
    runs = [(start, end) for start, end in silent_runs(silent_windows(samples)) if (end - start) * WINDOW_S >= MIN_PAUSE_S]
    silent_s = sum((end - start) * WINDOW_S for start, end in runs)
    score = 1.0 - silent_s / duration_s if duration_s else 0.0
    return {"score": round(max(score, 0.0), SCORE_DIGITS), "errors": [pause_error(start, end) for start, end in runs]}


register("audio_grade", audio_grade)
