import sqlite3

from pydantic import AwareDatetime, BaseModel, Field

from organon import clock
from organon.api.registry import OpContext, test_operation
from organon.errors import Conflict, ErrorCode
from organon.plugins.core import enable_core_types
from organon.store.paths import path_database


class ClockInput(BaseModel):
    now: AwareDatetime


class ClockOutput(BaseModel):
    now: AwareDatetime


class EmptyInput(BaseModel):
    pass


class RunJobsOutput(BaseModel):
    ran: int


class CreatePathRowInput(BaseModel):
    subject_id: str
    path_id: str = Field(min_length=1, max_length=200)
    title: str = Field(min_length=1, max_length=200)


class CreatePathRowOutput(BaseModel):
    path_id: str


@test_operation("clock")
def set_clock(body: ClockInput) -> ClockOutput:
    clock.set_fixed(body.now)
    return ClockOutput(now=clock.now())


@test_operation("clock_reset")
def reset_clock(body: EmptyInput) -> ClockOutput:
    clock.reset()
    return ClockOutput(now=clock.now())


@test_operation("run_jobs")
def run_jobs(body: EmptyInput, context: OpContext) -> RunJobsOutput:
    return RunJobsOutput(ran=context.runner.run_all_queued())


@test_operation("create_path_row")
def create_path_row(body: CreatePathRowInput, context: OpContext) -> CreatePathRowOutput:
    with path_database(context.settings.home, body.subject_id) as conn:
        try:
            conn.execute("INSERT INTO path (id, title) VALUES (?, ?)", (body.path_id, body.title))
        except sqlite3.IntegrityError as error:
            raise Conflict(ErrorCode.DUPLICATE, f"path {body.path_id} exists", "path_id") from error
        enable_core_types(conn, body.path_id)
    return CreatePathRowOutput(path_id=body.path_id)
