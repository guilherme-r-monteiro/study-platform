import hashlib
import os
from pathlib import Path

import av
import numpy as np

from organon.speech.engine import SpeechAudio

KEY_SEPARATOR = "\n"
SPEECH_FOLDER = ("files", "speech")
SPEECH_SUFFIX = ".m4a"
PARTIAL_SUFFIX = ".part"
CONTAINER_FORMAT = "ipod"
CODEC = "aac"
BIT_RATE = 64_000
LAYOUT = "mono"
FRAME_FORMAT = "flt"


def speech_key(text: str, voice: str, language: str, model_version: str) -> str:
    joined = KEY_SEPARATOR.join((text, voice, language, model_version))
    return hashlib.sha256(joined.encode("utf-8")).hexdigest()


def speech_path(subject_dir: Path, key: str) -> Path:
    return subject_dir.joinpath(*SPEECH_FOLDER, key + SPEECH_SUFFIX)


def _write(audio: SpeechAudio, target: Path) -> None:
    samples = np.ascontiguousarray(audio.samples, dtype=np.float32).reshape(1, -1)
    frame = av.AudioFrame.from_ndarray(samples, format=FRAME_FORMAT, layout=LAYOUT)
    frame.sample_rate = audio.sample_rate
    with av.open(str(target), mode="w", format=CONTAINER_FORMAT) as container:
        stream = container.add_stream(CODEC, rate=audio.sample_rate, layout=LAYOUT)
        stream.bit_rate = BIT_RATE
        for source in (frame, None):
            for packet in stream.encode(source):
                container.mux(packet)


def encode_m4a(audio: SpeechAudio, dest: Path) -> float:
    dest.parent.mkdir(parents=True, exist_ok=True)
    partial = dest.with_name(dest.name + PARTIAL_SUFFIX)
    try:
        _write(audio, partial)
        os.replace(partial, dest)
    finally:
        partial.unlink(missing_ok=True)
    return len(audio.samples) / audio.sample_rate
