import pytest

from organon.engine.file_types import detect_media_type, extension_of, require_media_type
from organon.errors import ErrorCode, Invalid

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
MP4_VIDEO = b"\x00\x00\x00\x18ftypisom\x00\x00\x02\x00isomiso2"
MP4_AUDIO = b"\x00\x00\x00\x18ftypM4A \x00\x00\x00\x00M4A mp42"
WAV = b"RIFF\x24\x00\x00\x00WAVEfmt "
WEBP = b"RIFF\x24\x00\x00\x00WEBPVP8 "
MIDI = b"MThd\x00\x00\x00\x06\x00\x00\x00\x01\x00\x60"
WEBM_AUDIO = b"\x1a\x45\xdf\xa3" + b"\x00" * 20 + b"\x83\x81\x02" + b"\x00" * 8
WEBM_VIDEO = b"\x1a\x45\xdf\xa3" + b"\x00" * 20 + b"\x83\x81\x01" + b"\x00" * 8


def test_signature_wins_over_name() -> None:
    assert require_media_type(PNG, "video/mp4", "photo.mp4") == "image/png"


def test_unknown_type_is_rejected() -> None:
    with pytest.raises(Invalid) as raised:
        require_media_type(b"En un lugar de la Mancha", "text/plain", "quijote.md")
    assert raised.value.code == ErrorCode.UNSUPPORTED_MEDIA_TYPE


@pytest.mark.parametrize(
    ("head", "expected"),
    [
        (PNG, "image/png"),
        (b"\xff\xd8\xff\xe0" + b"\x00" * 8, "image/jpeg"),
        (WEBP, "image/webp"),
        (WAV, "audio/wav"),
        (MIDI, "audio/midi"),
        (MP4_VIDEO, "video/mp4"),
        (MP4_AUDIO, "audio/mp4"),
        (WEBM_AUDIO, "audio/webm"),
        (WEBM_VIDEO, "video/webm"),
        (b"ID3\x04\x00\x00" + b"\x00" * 8, "audio/mpeg"),
        (b"\xff\xfb\x90\x00" + b"\x00" * 8, "audio/mpeg"),
        (b"%PDF-1.7\n", "application/pdf"),
    ],
)
def test_each_signature_gives_its_type(head: bytes, expected: str) -> None:
    assert detect_media_type(head, None) == expected


def test_declared_type_only_chooses_between_candidates() -> None:
    assert detect_media_type(MP4_VIDEO, "audio/mp4") == "audio/mp4"
    assert detect_media_type(PNG, "audio/mp4") == "image/png"
    assert detect_media_type(WEBM_VIDEO, "audio/webm;codecs=opus") == "audio/webm"


def test_extension_follows_the_type() -> None:
    assert [extension_of(name) for name in ("image/jpeg", "audio/mp4", "audio/midi")] == ["jpg", "m4a", "mid"]
