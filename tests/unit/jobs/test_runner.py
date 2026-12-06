import json
import sqlite3
from collections.abc import Callable

from organon.errors import ErrorCode, Invalid
from organon.jobs.runner import JobRunner
from organon.settings import Settings
from organon.store.db import open_subject
from organon.store.subjects import create_subject

Progress = Callable[[float], None]


def count_handler(conn: sqlite3.Connection, args: dict[str, int], report_progress: Progress) -> dict[str, int]:
    report_progress(0.5)
    return {"n": args["n"]}


def failing_handler(conn: sqlite3.Connection, args: dict[str, int], report_progress: Progress) -> None:
    raise Invalid(code=ErrorCode.UNKNOWN_JOB, message="bad args")


def crashing_handler(conn: sqlite3.Connection, args: dict[str, int], report_progress: Progress) -> None:
    raise RuntimeError("boom")


def make_runner(settings: Settings) -> tuple[JobRunner, str]:
    runner = JobRunner(settings)
    runner.register("count", count_handler)
    runner.register("fail", failing_handler)
    runner.register("crash", crashing_handler)
    return runner, create_subject(settings.home, "Spanish", "es")


def test_job_states_and_result(settings: Settings) -> None:
    runner, subject_id = make_runner(settings)
    job_id = runner.submit(subject_id, "count", {"n": 1})
    assert job_id.startswith("j-") and len(job_id) == 14
    assert runner.get(job_id).state == "queued"
    assert runner.run_all_queued() == 1
    job = runner.get(job_id)
    assert (job.state, job.result, job.progress, job.error) == ("done", {"n": 1}, 1.0, None)


def test_failed_handler_stores_typed_error(settings: Settings) -> None:
    runner, subject_id = make_runner(settings)
    typed = runner.submit(subject_id, "fail", {})
    crashed = runner.submit(subject_id, "crash", {})
    runner.run_all_queued()
    assert runner.get(typed).state == "failed"
    assert runner.get(typed).error == {"code": "unknown_job", "message": "bad args"}
    assert runner.get(crashed).error == {"code": "job_failed", "message": "boom"}
    row = open_subject(settings.home, subject_id).execute("SELECT error_json FROM job WHERE id = ?", (typed,)).fetchone()
    assert json.loads(row["error_json"])["code"] == "unknown_job"


def test_threads_run_submitted_jobs(settings: Settings) -> None:
    runner, subject_id = make_runner(settings)
    runner.start()
    try:
        job_id = runner.submit(subject_id, "count", {"n": 2})
        assert runner.wait(job_id, timeout_s=10).result == {"n": 2}
    finally:
        runner.stop()
