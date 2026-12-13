import json
import wave
from pathlib import Path

import av
import numpy as np

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parents[2] / "tests" / "fixtures" / "corpus" / "es-recall-6s.wav"
FIXTURES = HERE / "fixtures"
RECORDINGS = FIXTURES / "recordings"
SAMPLE_RATE = 16000
ROOM_TONE_RMS = 0.02
ROOM_TONE_SEED = 16
FULL_SCALE = 32767
GAP_START_S = 2.0
GAP_END_S = 3.5
REFERENCE = {"kind": "text", "text": "En un lugar de la Mancha, de cuyo nombre no quiero acordarme"}
SCORE_TOLERANCE = 0.02
CLEAN_TOLERANCE = 0.001


def read_source() -> np.ndarray:
    resampler = av.AudioResampler(format="s16", layout="mono", rate=SAMPLE_RATE)
    chunks = []
    with av.open(str(SOURCE)) as container:
        for frame in container.decode(audio=0):
            chunks.extend(piece.to_ndarray().reshape(-1) for piece in resampler.resample(frame))
        chunks.extend(piece.to_ndarray().reshape(-1) for piece in resampler.resample(None))
    return np.concatenate(chunks)


def with_room_tone(speech: np.ndarray) -> np.ndarray:
    noise = np.random.default_rng(ROOM_TONE_SEED).normal(0.0, ROOM_TONE_RMS * FULL_SCALE, len(speech))
    return np.clip(speech + noise, -FULL_SCALE, FULL_SCALE).astype(np.int16)


def with_gap(samples: np.ndarray) -> np.ndarray:
    gapped = samples.copy()
    gapped[round(GAP_START_S * SAMPLE_RATE) : round(GAP_END_S * SAMPLE_RATE)] = 0
    return gapped


def write_wav(path: Path, samples: np.ndarray) -> None:
    with wave.open(str(path), "wb") as target:
        target.setnchannels(1)
        target.setsampwidth(2)
        target.setframerate(SAMPLE_RATE)
        target.writeframes(samples.tobytes())


def write_json(path: Path, content: dict) -> None:
    path.write_text(json.dumps(content, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    RECORDINGS.mkdir(parents=True, exist_ok=True)
    clean = with_room_tone(read_source())
    gap = with_gap(clean)
    write_wav(FIXTURES / "recording-gap.wav", gap)
    write_wav(RECORDINGS / "recording-gap.wav", gap)
    write_wav(RECORDINGS / "recording-clean.wav", clean)
    expected_gap = {
        "reference": REFERENCE,
        "expected_score": 0.75,
        "tolerance": SCORE_TOLERANCE,
        "expected_errors": [{"start_s": GAP_START_S, "end_s": GAP_END_S, "label": "pause"}],
    }
    write_json(RECORDINGS / "recording-gap.json", expected_gap)
    write_json(RECORDINGS / "recording-clean.json", {"reference": REFERENCE, "expected_score": 1.0, "tolerance": CLEAN_TOLERANCE, "expected_errors": []})


if __name__ == "__main__":
    main()
