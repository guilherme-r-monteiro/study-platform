from pydantic import AwareDatetime, BaseModel

from organon import clock
from organon.api.registry import OpContext, test_operation


class ClockInput(BaseModel):
    now: AwareDatetime


class ClockOutput(BaseModel):
    now: AwareDatetime


class EmptyInput(BaseModel):
    pass


class RunJobsOutput(BaseModel):
    ran: int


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
