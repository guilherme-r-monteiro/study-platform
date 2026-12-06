from enum import StrEnum

from pydantic import BaseModel, Field

DEFAULT_PAGE_SIZE = 50
MAX_PAGE_SIZE = 500


class SourceType(StrEnum):
    BOOK = "book"
    PDF = "pdf"
    WEB = "web"
    AUDIO = "audio"
    VIDEO = "video"
    COURSE = "course"
    SLIDES = "slides"
    TEXT = "text"


class IngestState(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"


class AddSourceIn(BaseModel):
    subject_id: str = Field(min_length=1)
    url: str | None = None
    file_path: str | None = None
    type: SourceType
    language: str = Field(min_length=2, max_length=35)
    title: str = Field(min_length=1, max_length=500)
    ingestor: str | None = None
    parent_id: str | None = None
    license_note: str | None = None


class AddSourceOut(BaseModel):
    source_id: str
    job_id: str | None
    duplicate: bool


class SourceOut(BaseModel):
    source_id: str
    title: str
    type: SourceType
    language: str
    origin_url: str | None
    origin_path: str | None
    entered_at: str
    sha256: str | None
    bytes: int | None
    license_note: str | None
    parent_id: str | None
    ingest_state: IngestState


class ListSourcesIn(BaseModel):
    subject_id: str = Field(min_length=1)
    limit: int = Field(default=DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE)
    cursor: str | None = None


class ListSourcesOut(BaseModel):
    sources: list[SourceOut]
    next_cursor: str | None
