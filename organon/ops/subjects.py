from pathlib import Path

from pydantic import BaseModel, Field, JsonValue

from organon.api.registry import OpContext, operation
from organon.jobs.runner import JobState
from organon.paths import service
from organon.store import subjects
from organon.store.paths import path_database
from organon.store.registry_file import ActivePath, RegistryFile, SubjectEntry, SubjectKind

BCP47_PATTERN = r"^[A-Za-z]{2,8}(-[A-Za-z0-9]{1,8})*$"


class CreateSubjectInput(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    language: str = Field(min_length=2, max_length=35, pattern=BCP47_PATTERN)


class CreateSubjectOutput(BaseModel):
    subject_id: str


class ListSubjectsInput(BaseModel):
    pass


class PathRef(BaseModel):
    path_id: str
    title: str
    active: bool


class SubjectSummary(BaseModel):
    subject_id: str
    title: str
    language: str
    paths: list[PathRef] = []


class ListSubjectsOutput(BaseModel):
    subjects: list[SubjectSummary]


class GetJobInput(BaseModel):
    job_id: str = Field(min_length=1)


class GetJobOutput(BaseModel):
    job_id: str
    kind: str
    state: JobState
    progress: float
    result: JsonValue = None
    error: dict[str, str] | None = None


@operation("create_subject", who={"agent"}, writes=True)
def create_subject(body: CreateSubjectInput, context: OpContext) -> CreateSubjectOutput:
    subject_id = subjects.create_subject(context.settings.home, body.title, body.language)
    return CreateSubjectOutput(subject_id=subject_id)


def _path_refs(home: Path, subject_id: str, active: ActivePath | None) -> list[PathRef]:
    with path_database(home, subject_id) as conn:
        summaries = service.list_paths(conn, subject_id, active)
    return [PathRef(path_id=p.path_id, title=p.title, active=p.active) for p in summaries]


def _subject_summary(home: Path, entry: SubjectEntry, active: ActivePath | None) -> SubjectSummary:
    paths = [] if entry.kind == SubjectKind.LEGACY else _path_refs(home, entry.subject_id, active)
    return SubjectSummary(subject_id=entry.subject_id, title=entry.title, language=entry.language, paths=paths)


@operation("list_subjects", who={"agent", "web"}, writes=False)
def list_subjects(body: ListSubjectsInput, context: OpContext) -> ListSubjectsOutput:
    home = context.settings.home
    registry = RegistryFile(home)
    active = registry.active()
    return ListSubjectsOutput(subjects=[_subject_summary(home, entry, active) for entry in registry.subjects()])


@operation("get_job", who={"agent", "web"}, writes=False)
def get_job(body: GetJobInput, context: OpContext) -> GetJobOutput:
    return GetJobOutput.model_validate(context.runner.get(body.job_id).model_dump())
