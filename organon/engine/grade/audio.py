from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, JsonValue, ValidationError

from organon.errors import STATUS_INTERNAL, ErrorCode, NotFound, OrganonError
from organon.plugins.host import PluginHost, split_grader_reference

AUDIO_GRADE_METHOD = "audio_grade"
MAX_TIME_MS = 60_000
MS_PER_S = 1000.0
Fraction = Field(ge=0.0, le=1.0)
Seconds = Field(ge=0.0)


class AudioError(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    start_s: float = Seconds
    end_s: float = Seconds
    label: str
    message: str


class AudioSegment(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    start_s: float = Seconds
    end_s: float = Seconds
    score: float = Fraction


class AudioGradeResult(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    score: float = Fraction
    errors: list[AudioError]
    segments: list[AudioSegment] | None = None

    def stored(self) -> dict[str, JsonValue]:
        dump = self.model_dump()
        return {"errors": dump["errors"], "segments": dump["segments"] or []}


class AudioGraderFailed(OrganonError):
    def __init__(self, code: str, message: str = "") -> None:
        super().__init__(code, message or f"the audio grader failed: {code}", None, STATUS_INTERNAL)


def _limit_s(time_ms: JsonValue) -> float:
    limited = time_ms if isinstance(time_ms, int | float) and not isinstance(time_ms, bool) and time_ms > 0 else MAX_TIME_MS
    return min(limited, MAX_TIME_MS) / MS_PER_S


def _time_limit_s(kind_fields: dict[str, JsonValue]) -> float:
    limits = kind_fields.get("limits")
    return _limit_s(limits.get("time_ms") if isinstance(limits, dict) else None)


def grade_audio(
    host: PluginHost, grader_ref: str, recording: Path, reference: dict[str, JsonValue], body: dict[str, JsonValue]
) -> AudioGradeResult:
    wanted = split_grader_reference(grader_ref)
    try:
        grader = host.newest_confirmed(wanted.plugin_id, wanted.major)
    except NotFound as error:
        raise AudioGraderFailed(error.code, error.message) from error
    params: dict[str, JsonValue] = {"recording_path": str(recording.resolve()), "reference": reference, "body": body}
    try:
        reply = host.call_worker(
            grader.plugin_id, grader.version, AUDIO_GRADE_METHOD, params, _time_limit_s(grader.manifest.kind_fields)
        )
    except OrganonError as error:
        raise AudioGraderFailed(error.code, error.message) from error
    try:
        return AudioGradeResult.model_validate(reply)
    except ValidationError as error:
        raise AudioGraderFailed(ErrorCode.PLUGIN_RESULT_INVALID, f"{grader_ref} gave an invalid result: {error}") from error

