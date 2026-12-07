import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from organon.speech.transcriber import Segment, transcribe


class StubWhisper:
    def __init__(self, folder: str, **options: object) -> None:
        pass

    def transcribe(self, path: str, **options: object) -> tuple[list[SimpleNamespace], SimpleNamespace]:
        heard = [SimpleNamespace(start=0.0, end=21.7, text=" hola ")]
        return heard, SimpleNamespace(duration=19.98)


def test_segment_ends_inside_the_media(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "faster_whisper", SimpleNamespace(WhisperModel=StubWhisper))
    weights = tmp_path / "faster-whisper-small" / "model.bin"
    weights.parent.mkdir()
    weights.write_bytes(b"")
    assert transcribe(tmp_path / "talk.mp4", "es", tmp_path, 1) == [Segment(0.0, 19.98, "hola")]
