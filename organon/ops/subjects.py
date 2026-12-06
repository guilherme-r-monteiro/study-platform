from pydantic import BaseModel, Field, JsonValue

from organon.api.registry import OpContext, operation
from organon.jobs.runner import JobState
from organon.store import subjects
from organon.store.registry_file import RegistryFile

BCP47_PATTERN = r"^[A-Za-z]{2,8}(-[A-Za-z0-9]{1,8})*$"


class CreateSubjectInput(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    language: str = Field(min_length=2, max_length=35, pattern=BCP47_PATTERN)


class CreateSubjectOutput(BaseModel):
    subject_id: str


class ListSubjectsInput(BaseModel):
    pass


class SubjectSummary(BaseModel):
    subject_id: str
    title: str
    language: str
    paths: list[str] = []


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


@operation("list_subjects", who={"agent", "web"}, writes=False)
def list_subjects(body: ListSubjectsInput, context: OpContext) -> ListSubjectsOutput:
    entries = RegistryFile(context.settings.home).subjects()
    return ListSubjectsOutput(
        subjects=[SubjectSummary(subject_id=e.subject_id, title=e.title, language=e.language) for e in entries]
    )


@operation("get_job", who={"agent", "web"}, writes=False)
def get_job(body: GetJobInput, context: OpContext) -> GetJobOutput:
    return GetJobOutput.model_validate(context.runner.get(body.job_id).model_dump())
