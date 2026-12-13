from collections.abc import Callable
from dataclasses import dataclass

from organon.errors import ErrorCode, Invalid

HEAD_BYTES = 4096
FILE_FIELD = "file"
RIFF = b"RIFF"
RIFF_FORM_AT = 8
RIFF_FORM_END = 12
FTYP_AT = 4
FTYP_END = 8
MP4_BRAND_END = 12
MP4_AUDIO_BRANDS = (b"M4A ", b"M4B ")
EBML = b"\x1a\x45\xdf\xa3"
TRACK_TYPE_AUDIO = b"\x83\x81\x02"
MPEG_SYNC_MASK = 0xE0
MPEG_SYNC_FIRST = 0xFF
MIN_MPEG_HEAD = 2


@dataclass(frozen=True)
class MediaKind:
    media_type: str
    extension: str


PNG = MediaKind("image/png", "png")
JPEG = MediaKind("image/jpeg", "jpg")
WEBP = MediaKind("image/webp", "webp")
WAV = MediaKind("audio/wav", "wav")
WEBM_AUDIO = MediaKind("audio/webm", "webm")
WEBM_VIDEO = MediaKind("video/webm", "webm")
MP4_AUDIO = MediaKind("audio/mp4", "m4a")
MP4_VIDEO = MediaKind("video/mp4", "mp4")
MPEG_AUDIO = MediaKind("audio/mpeg", "mp3")
MIDI = MediaKind("audio/midi", "mid")
PDF = MediaKind("application/pdf", "pdf")

ALL_KINDS = (PNG, JPEG, WEBP, WAV, WEBM_AUDIO, WEBM_VIDEO, MP4_AUDIO, MP4_VIDEO, MPEG_AUDIO, MIDI, PDF)
EXTENSIONS = {kind.media_type: kind.extension for kind in ALL_KINDS}
MAX_FILE_BYTES = 200 * 1024 * 1024


def _riff(form: bytes, head: bytes) -> bool:
    return head.startswith(RIFF) and head[RIFF_FORM_AT:RIFF_FORM_END] == form


def _mpeg(head: bytes) -> bool:
    if head.startswith(b"ID3"):
        return True
    return len(head) >= MIN_MPEG_HEAD and head[0] == MPEG_SYNC_FIRST and head[1] & MPEG_SYNC_MASK == MPEG_SYNC_MASK


def _mp4_candidates(head: bytes) -> tuple[MediaKind, ...]:
    audio_first = head[FTYP_END:MP4_BRAND_END] in MP4_AUDIO_BRANDS
    return (MP4_AUDIO, MP4_VIDEO) if audio_first else (MP4_VIDEO, MP4_AUDIO)


def _webm_candidates(head: bytes) -> tuple[MediaKind, ...]:
    return (WEBM_AUDIO, WEBM_VIDEO) if TRACK_TYPE_AUDIO in head else (WEBM_VIDEO, WEBM_AUDIO)


Signature = Callable[[bytes], tuple[MediaKind, ...] | None]

SIGNATURES: tuple[Signature, ...] = (
    lambda head: (PNG,) if head.startswith(b"\x89PNG\r\n\x1a\n") else None,
    lambda head: (JPEG,) if head.startswith(b"\xff\xd8\xff") else None,
    lambda head: (WEBP,) if _riff(b"WEBP", head) else None,
    lambda head: (WAV,) if _riff(b"WAVE", head) else None,
    lambda head: _webm_candidates(head) if head.startswith(EBML) else None,
    lambda head: _mp4_candidates(head) if head[FTYP_AT:FTYP_END] == b"ftyp" else None,
    lambda head: (MIDI,) if head.startswith(b"MThd") else None,
    lambda head: (PDF,) if head.startswith(b"%PDF-") else None,
    lambda head: (MPEG_AUDIO,) if _mpeg(head) else None,
)


def _declared_base(declared: str | None) -> str:
    return (declared or "").split(";")[0].strip().lower()


def detect_media_type(head: bytes, declared: str | None) -> str | None:
    for signature in SIGNATURES:
        candidates = signature(head)
        if candidates is not None:
            chosen = next((kind for kind in candidates if kind.media_type == _declared_base(declared)), candidates[0])
            return chosen.media_type
    return None


def require_media_type(head: bytes, declared: str | None, name: str) -> str:
    media_type = detect_media_type(head, declared)
    if media_type is None:
        raise Invalid(ErrorCode.UNSUPPORTED_MEDIA_TYPE, f"the file {name or 'upload'} is not a supported media type", FILE_FIELD)
    return media_type


def extension_of(media_type: str) -> str:
    return EXTENSIONS[media_type]
