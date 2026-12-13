import os
import threading
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Protocol

import numpy as np
from numpy.typing import NDArray

from organon.errors import ErrorCode, Invalid, OrganonError
from organon.settings import Settings
from organon.setup_models import KOKORO_MODEL_FILE, KOKORO_MODEL_NAME, KOKORO_VOICES_FILE, models_dir
from organon.speech.voices import primary_language

ENGINE_VARIABLE = "ORGANON_SPEECH_ENGINE"
FAKE_ENGINE = "fake"
KOKORO_MODEL_VERSION = "kokoro-v1.0"
FAKE_MODEL_VERSION = "fake-1"
FAKE_SAMPLE_RATE = 24_000
FAKE_TONE_HZ = 440.0
FAKE_AMPLITUDE = 0.3
FAKE_SECONDS_PER_CHARACTER = 0.05
KOKORO_LANGUAGES: dict[str, str] = {
    "es": "es",
    "en": "en-us",
    "en-us": "en-us",
    "en-gb": "en-gb",
    "pt": "pt-br",
    "pt-br": "pt-br",
    "fr": "fr-fr",
    "fr-fr": "fr-fr",
    "it": "it",
    "hi": "hi",
    "ja": "ja",
    "zh": "cmn",
    "cmn": "cmn",
}


@dataclass(frozen=True)
class SpeechAudio:
    samples: NDArray[np.float32]
    sample_rate: int


class SpeechEngine(Protocol):
    name: str
    model_version: str

    def synthesize(self, text: str, voice: str, language: str) -> SpeechAudio: ...


class FakeEngine:
    name = FAKE_ENGINE
    model_version = FAKE_MODEL_VERSION

    def synthesize(self, text: str, voice: str, language: str) -> SpeechAudio:
        count = round(len(text) * FAKE_SECONDS_PER_CHARACTER * FAKE_SAMPLE_RATE)
        seconds = np.arange(count, dtype=np.float64) / FAKE_SAMPLE_RATE
        tone = FAKE_AMPLITUDE * np.sin(2 * np.pi * FAKE_TONE_HZ * seconds)
        return SpeechAudio(samples=tone.astype(np.float32), sample_rate=FAKE_SAMPLE_RATE)


def espeak_language(language: str) -> str:
    code = KOKORO_LANGUAGES.get(language.lower()) or KOKORO_LANGUAGES.get(primary_language(language))
    if code is None:
        raise Invalid(ErrorCode.VOICE_NOT_AVAILABLE, f"no voice for the language {language}", "language")
    return code


class KokoroModel(Protocol):
    def create(self, text: str, voice: str, lang: str) -> tuple[NDArray[np.float32], int]: ...


def _open_model(folder: Path) -> KokoroModel:
    model_file = folder / KOKORO_MODEL_FILE
    voices_file = folder / KOKORO_VOICES_FILE
    if not (model_file.is_file() and voices_file.is_file()):
        raise OrganonError(
            ErrorCode.MODEL_NOT_INSTALLED, f"the model {KOKORO_MODEL_NAME} is not downloaded: run organon setup"
        )
    from kokoro_onnx import Kokoro

    return Kokoro(str(model_file), str(voices_file))


class KokoroEngine:
    name = "kokoro"
    model_version = KOKORO_MODEL_VERSION

    def __init__(self, models_dir: Path) -> None:
        self._folder = models_dir
        self._lock = threading.Lock()
        self._model: KokoroModel | None = None

    def synthesize(self, text: str, voice: str, language: str) -> SpeechAudio:
        code = espeak_language(language)
        with self._lock:
            if self._model is None:
                self._model = _open_model(self._folder)
            samples, sample_rate = self._model.create(text, voice=voice, lang=code)
        return SpeechAudio(samples=np.asarray(samples, dtype=np.float32), sample_rate=int(sample_rate))


@cache
def _kokoro_engine(folder: Path) -> KokoroEngine:
    return KokoroEngine(folder)


def load_engine(settings: Settings) -> SpeechEngine:
    if os.environ.get(ENGINE_VARIABLE) == FAKE_ENGINE:
        return FakeEngine()
    return _kokoro_engine(models_dir(settings.home) / KOKORO_MODEL_NAME)
