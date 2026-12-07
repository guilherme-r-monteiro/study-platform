from dataclasses import dataclass
from pathlib import Path

WHISPER_MODEL_NAME = "faster-whisper-small"
WHISPER_WEIGHTS_FILE = "model.bin"
TIME_DECIMALS = 2
UNDETERMINED_LANGUAGE = "und"


class ModelMissing(Exception):
    pass


@dataclass(frozen=True)
class Segment:
    start_s: float
    end_s: float
    text: str


def whisper_language(language: str) -> str | None:
    primary = language.split("-")[0].lower()
    return None if primary in ("", UNDETERMINED_LANGUAGE) else primary


def transcribe(path: Path, language: str, model_dir: Path, threads: int) -> list[Segment]:
    folder = model_dir / WHISPER_MODEL_NAME
    if not (folder / WHISPER_WEIGHTS_FILE).is_file():
        raise ModelMissing(f"no speech model in {folder}; run organon setup")
    from faster_whisper import WhisperModel

    model = WhisperModel(str(folder), device="cpu", compute_type="int8", cpu_threads=threads)
    segments, info = model.transcribe(str(path), language=whisper_language(language), vad_filter=True)
    return [
        Segment(
            round(min(segment.start, info.duration), TIME_DECIMALS),
            round(min(segment.end, info.duration), TIME_DECIMALS),
            segment.text.strip(),
        )
        for segment in segments
        if segment.text.strip()
    ]
