from pathlib import Path

import av
import pytest

from organon.speech.cache import encode_m4a, speech_key, speech_path
from organon.speech.engine import FakeEngine

BASE = ("hola", "ef_dora", "es", "kokoro-v1.0")
SECONDS_TOLERANCE = 0.1


@pytest.mark.parametrize("position", range(4))
def test_key_changes_with_each_input(position: int) -> None:
    changed = tuple("other" if index == position else value for index, value in enumerate(BASE))
    assert speech_key(*changed) != speech_key(*BASE)
    assert speech_key(*BASE) == speech_key(*BASE)


def test_path_is_under_the_subject_files(tmp_path: Path) -> None:
    assert speech_path(tmp_path, "abc") == tmp_path / "files" / "speech" / "abc.m4a"


def test_encode_gives_playable_m4a(tmp_path: Path) -> None:
    audio = FakeEngine().synthesize("x" * 40, "ef_dora", "es")
    dest = speech_path(tmp_path, "abc")
    seconds = encode_m4a(audio, dest)
    with av.open(str(dest)) as container:
        assert container.streams.audio[0].codec_context.name == "aac"
        assert abs(container.duration / 1_000_000 - seconds) < SECONDS_TOLERANCE
    assert abs(seconds - 2.0) < SECONDS_TOLERANCE
    assert [path.name for path in dest.parent.iterdir()] == ["abc.m4a"]
