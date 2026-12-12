import sqlite3
from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, JsonValue, TypeAdapter, ValidationError, model_validator

from organon.errors import ErrorCode

MAX_MEDIA = 10
FILES_FOLDER = "files"
MEDIA_URL = "/media/{subject_id}/{file}"
RANGE_FRAGMENT = "#t={start},{end}"
MODEL_SUFFIXES = (".glb", ".gltf")
NUMBER_FORMAT = "g"
MAIN_DATABASE = "main"
DATABASE_NAME = 1
DATABASE_FILE = 2


class _Ref(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_id: str = Field(min_length=1)


class _FileRef(_Ref):
    file: str = Field(min_length=1)
    alt: str = Field(min_length=1)


class ImageRef(_FileRef):
    kind: Literal["image"]


class ImageRegionRef(_FileRef):
    kind: Literal["image_region"]
    region: tuple[float, float, float, float]

    @model_validator(mode="after")
    def inside_the_image(self) -> "ImageRegionRef":
        x0, y0, x1, y1 = self.region
        if not (0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1):
            raise ValueError("region must be [x0, y0, x1, y1] with 0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1")
        return self


class Model3dRef(_FileRef):
    kind: Literal["model3d"]

    @model_validator(mode="after")
    def model_file(self) -> "Model3dRef":
        if not self.file.lower().endswith(MODEL_SUFFIXES):
            raise ValueError("a 3D model file is .glb or .gltf")
        return self


class _RangeRef(_Ref):
    start_s: float = Field(ge=0, allow_inf_nan=False)
    end_s: float = Field(allow_inf_nan=False)

    @model_validator(mode="after")
    def ordered(self) -> "_RangeRef":
        if self.start_s >= self.end_s:
            raise ValueError("start_s must be below end_s")
        return self


class AudioRangeRef(_RangeRef):
    kind: Literal["audio_range"]


class VideoRangeRef(_RangeRef):
    kind: Literal["video_range"]


MediaRef = Annotated[
    ImageRef | ImageRegionRef | AudioRangeRef | VideoRangeRef | Model3dRef, Field(discriminator="kind")
]
MEDIA_REF = TypeAdapter(MediaRef)
FILE_KINDS = frozenset({"image", "image_region", "model3d"})


class MediaProblem(Exception):
    def __init__(self, index: int, message: str, code: ErrorCode = ErrorCode.SCHEMA_VIOLATION) -> None:
        super().__init__(message)
        self.index = index
        self.message = message
        self.code = code


def files_root(conn: sqlite3.Connection) -> Path | None:
    database = next((row[DATABASE_FILE] for row in conn.execute("PRAGMA database_list") if row[DATABASE_NAME] == MAIN_DATABASE), "")
    return Path(database).parent / FILES_FOLDER if database else None


def _duration_s(path: Path) -> float | None:
    import av

    try:
        with av.open(str(path)) as container:
            return None if container.duration is None else container.duration / av.time_base
    except av.error.FFmpegError:
        return None


def _source_path(conn: sqlite3.Connection, root: Path | None, source_id: str) -> tuple[Path | None, str | None]:
    row = conn.execute("SELECT raw_path FROM source WHERE id = ?", (source_id,)).fetchone()
    if row is None:
        return None, f"no source {source_id}"
    if row["raw_path"] is None or root is None:
        return None, f"source {source_id} has no file"
    return root.parent / row["raw_path"], None


def _file_problem(root: Path | None, file: str) -> str | None:
    if root is None:
        return "the subject files are not reachable"
    target = (root / file).resolve()
    if not (target.is_relative_to(root.resolve()) and target.is_file()):
        return f"no file {file} under the subject files"
    return None


def _range_problem(path: Path | None, ref: Any) -> str | None:
    duration = None if path is None or not path.is_file() else _duration_s(path)
    if duration is None:
        return f"the duration of source {ref.source_id} is not known"
    if ref.end_s > duration:
        return f"end_s {ref.end_s:g} is past the end of the source, {duration:.2f} s"
    return None


def _problem(conn: sqlite3.Connection, root: Path | None, ref: Any) -> str | None:
    path, missing = _source_path(conn, root, ref.source_id)
    if missing is not None:
        return missing
    if ref.kind in FILE_KINDS:
        return _file_problem(root, ref.file)
    return _range_problem(path, ref)


def media_problems(conn: sqlite3.Connection, media: list[JsonValue]) -> list[MediaProblem]:
    root = files_root(conn)
    problems: list[MediaProblem] = []
    for index, entry in enumerate(media):
        try:
            ref = MEDIA_REF.validate_python(entry)
        except ValidationError as error:
            problems.append(MediaProblem(index, error.errors()[0]["msg"]))
            continue
        if (message := _problem(conn, root, ref)) is not None:
            problems.append(MediaProblem(index, message))
    return problems


def _raw_url(subject_id: str, file: str) -> str:
    return MEDIA_URL.format(subject_id=subject_id, file=file)


def _entry_url(conn: sqlite3.Connection, subject_id: str, entry: dict[str, Any]) -> str:
    if "file" in entry:
        return _raw_url(subject_id, entry["file"])
    row = conn.execute("SELECT raw_path FROM source WHERE id = ?", (entry["source_id"],)).fetchone()
    raw = Path(row["raw_path"]).relative_to(FILES_FOLDER).as_posix() if row and row["raw_path"] else ""
    fragment = RANGE_FRAGMENT.format(start=format(entry["start_s"], NUMBER_FORMAT), end=format(entry["end_s"], NUMBER_FORMAT))
    return _raw_url(subject_id, raw) + fragment


def with_urls(conn: sqlite3.Connection, subject_id: str, media: list[JsonValue]) -> list[JsonValue]:
    return [{**entry, "url": _entry_url(conn, subject_id, entry)} for entry in media if isinstance(entry, dict)]
