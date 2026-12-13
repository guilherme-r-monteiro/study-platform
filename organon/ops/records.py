from pydantic import AwareDatetime, BaseModel, Field

from organon import clock
from organon.api.registry import OpContext, operation
from organon.plugins.core import require_path
from organon.records.learner_record import LearnerRecord, learner_record
from organon.records.since import RecordsSince, records_since
from organon.records.subject_record import SubjectRecord, subject_record
from organon.store.paths import path_database
from organon.store.registry_file import RegistryFile

DEFAULT_PAGE = 200
MAX_PAGE = 500


class SubjectRecordInput(BaseModel):
    subject_id: str


class LearnerRecordInput(BaseModel):
    subject_id: str
    path_id: str
    limit: int = Field(default=DEFAULT_PAGE, ge=1, le=MAX_PAGE)
    cursor: str | None = None


class RecordsSinceInput(LearnerRecordInput):
    since: AwareDatetime


@operation("get_subject_record", who={"agent"}, writes=False)
def get_subject_record(body: SubjectRecordInput, context: OpContext) -> SubjectRecord:
    with path_database(context.settings.home, body.subject_id) as conn:
        return subject_record(conn, RegistryFile(context.settings.home), body.subject_id)


@operation("get_learner_record", who={"agent"}, writes=False)
def get_learner_record(body: LearnerRecordInput, context: OpContext) -> LearnerRecord:
    with path_database(context.settings.home, body.subject_id) as conn:
        require_path(conn, body.path_id)
        return learner_record(conn, body.subject_id, body.path_id, clock.now(), body.limit, body.cursor)


@operation("get_records_since", who={"agent"}, writes=False)
def get_records_since(body: RecordsSinceInput, context: OpContext) -> RecordsSince:
    with path_database(context.settings.home, body.subject_id) as conn:
        require_path(conn, body.path_id)
        return records_since(conn, body.subject_id, body.path_id, body.since, body.limit, body.cursor)
