import sqlite3

from pydantic import BaseModel, Field

from organon.api.registry import OpContext, operation
from organon.engine import params
from organon.engine.params import FitReason, StoredNote
from organon.jobs.param_jobs import FIT_PARAMS_JOB, queued_fit_job
from organon.store.paths import path_database

INSTALL_COMMAND = 'pip install -e ".[optimizer]"'


class SubjectRef(BaseModel):
    subject_id: str = Field(min_length=1)


class FitParametersOut(BaseModel):
    job_id: str


class FitNote(StoredNote):
    install_command: str | None


class GetFsrsParamsOut(BaseModel):
    params: list[float]
    source: params.ParameterSource
    fitted_at: str | None
    review_count: int
    note: FitNote | None


@operation("fit_parameters", who={"agent", "web"}, writes=True)
def fit_parameters(body: SubjectRef, context: OpContext) -> FitParametersOut:
    with path_database(context.settings.home, body.subject_id) as conn:
        queued = queued_fit_job(conn)
    job_id = queued or context.runner.submit(body.subject_id, FIT_PARAMS_JOB, {})
    return FitParametersOut(job_id=job_id)


def _note(conn: sqlite3.Connection) -> FitNote | None:
    stored = params.stored_note(conn)
    if stored is None:
        return None
    command = INSTALL_COMMAND if stored.reason == FitReason.OPTIMIZER_NOT_INSTALLED else None
    return FitNote(**stored.model_dump(), install_command=command)


@operation("get_fsrs_params", who={"agent", "web"}, writes=False)
def get_fsrs_params(body: SubjectRef, context: OpContext) -> GetFsrsParamsOut:
    with path_database(context.settings.home, body.subject_id) as conn:
        values, source = params.current_parameters(conn)
        newest = params.newest_fit(conn)
        return GetFsrsParamsOut(
            params=values,
            source=source,
            fitted_at=None if newest is None else newest[0].isoformat(),
            review_count=params.review_count(conn),
            note=_note(conn),
        )
