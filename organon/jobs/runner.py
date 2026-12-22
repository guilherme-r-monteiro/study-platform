import json
import logging
import itertools
import queue
import secrets
import sqlite3
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, JsonValue

from organon import clock
from organon.errors import ErrorCode, Invalid, NotFound, OrganonError
from organon.settings import Settings
from organon.store.db import open_subject, subject_id_of
from organon.store.registry_file import RegistryFile

JOB_ID_PREFIX = "j-"
JOB_ID_BYTES = 6
POLL_SECONDS = 0.5
DONE_PROGRESS = 1.0
IDLE_TIMEOUT_S = 900.0
HIGH_PRIORITY_KINDS = frozenset({"transcribe_recall"})
HIGH_PRIORITY = 0
NORMAL_PRIORITY = 1

LOGGER = logging.getLogger(__name__)

ProgressReporter = Callable[[float], None]
JobHandler = Callable[[sqlite3.Connection, Any, ProgressReporter], JsonValue]
StartedJobs = queue.SimpleQueue[tuple[str, str]]

_started_jobs: ContextVar[StartedJobs | None] = ContextVar("started_jobs", default=None)


@contextmanager
def track_started_jobs() -> Iterator[StartedJobs]:
    started: StartedJobs = queue.SimpleQueue()
    token = _started_jobs.set(started)
    try:
        yield started
    finally:
        _started_jobs.reset(token)


def priority_of(kind: str) -> int:
    return HIGH_PRIORITY if kind in HIGH_PRIORITY_KINDS else NORMAL_PRIORITY


class JobState(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"


class JobRecord(BaseModel):
    job_id: str
    kind: str
    state: JobState
    progress: float
    result: JsonValue = None
    error: dict[str, str] | None = None


def _load(value: str | None) -> Any:
    return None if value is None else json.loads(value)


def _record(row: sqlite3.Row) -> JobRecord:
    return JobRecord(
        job_id=row["id"],
        kind=row["kind"],
        state=JobState(row["state"]),
        progress=row["progress"],
        result=_load(row["result_json"]),
        error=_load(row["error_json"]),
    )


def _error_of(exc: Exception) -> dict[str, str]:
    if isinstance(exc, OrganonError):
        return {"code": exc.code, "message": exc.message}
    return {"code": ErrorCode.JOB_FAILED, "message": str(exc)}


def queue_job(conn: sqlite3.Connection, kind: str, args: JsonValue, subject_id: str | None = None) -> str:
    job_id = JOB_ID_PREFIX + secrets.token_hex(JOB_ID_BYTES)
    conn.execute(
        "INSERT INTO job (id, kind, args_json, state, progress, created_at) VALUES (?, ?, ?, ?, 0, ?)",
        (job_id, kind, json.dumps(args), JobState.QUEUED, clock.now().isoformat()),
    )
    started = _started_jobs.get()
    if started is not None:
        started.put((subject_id or subject_id_of(conn), job_id))
    return job_id


class JobRunner:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._handlers: dict[str, JobHandler] = {}
        self._wakeups: queue.PriorityQueue[tuple[int, int, str, str]] = queue.PriorityQueue()
        self._sequence = itertools.count()
        self._stopping = threading.Event()
        self._threads: list[threading.Thread] = []

    def register(self, kind: str, handler: JobHandler) -> None:
        self._handlers = {**self._handlers, kind: handler}

    def submit(self, subject_id: str, kind: str, args: JsonValue) -> str:
        if kind not in self._handlers:
            raise Invalid(code=ErrorCode.UNKNOWN_JOB_KIND, message=f"no handler for job kind {kind}")
        conn = open_subject(self.settings.home, subject_id)
        try:
            job_id = queue_job(conn, kind, args, subject_id)
            conn.commit()
        finally:
            conn.close()
        self._wake(subject_id, job_id, kind)
        return job_id

    def get(self, job_id: str) -> JobRecord:
        for subject_id in self._subject_ids():
            conn = open_subject(self.settings.home, subject_id)
            try:
                row = conn.execute("SELECT * FROM job WHERE id = ?", (job_id,)).fetchone()
            finally:
                conn.close()
            if row is not None:
                return _record(row)
        raise NotFound(code=ErrorCode.UNKNOWN_JOB, message=f"no job {job_id}", field="job_id")

    def wait(self, job_id: str, timeout_s: float) -> JobRecord:
        deadline = time.monotonic() + timeout_s
        record = self.get(job_id)
        while record.state in (JobState.QUEUED, JobState.RUNNING) and time.monotonic() < deadline:
            time.sleep(POLL_SECONDS / 10)
            record = self.get(job_id)
        return record

    def settle(self, subject_id: str, job_ids: list[str], timeout_s: float = IDLE_TIMEOUT_S) -> list[JobRecord]:
        for job_id in job_ids:
            self._run(subject_id, job_id)
        return [self.wait(job_id, timeout_s) for job_id in job_ids]

    def run_started(self, started: StartedJobs) -> None:
        while not started.empty():
            self._run(*started.get())

    def run_all_queued(self, timeout_s: float = IDLE_TIMEOUT_S) -> int:
        ran = 0
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            queued = self._queued()
            for subject_id, job_id, _ in queued:
                ran += self._run(subject_id, job_id)
            if not queued and not self._has_state(JobState.RUNNING):
                break
            if not queued:
                time.sleep(POLL_SECONDS)
        return ran

    def _wake(self, subject_id: str, job_id: str, kind: str) -> None:
        self._wakeups.put((priority_of(kind), next(self._sequence), subject_id, job_id))

    def wake_queued(self) -> None:
        for subject_id, job_id, kind in self._queued():
            self._wake(subject_id, job_id, kind)

    def start(self) -> None:
        self._stopping.clear()
        self.wake_queued()
        self._threads = [
            threading.Thread(target=self._loop, name=f"organon-job-{n}", daemon=True)
            for n in range(self.settings.job_threads)
        ]
        for thread in self._threads:
            thread.start()

    def stop(self) -> None:
        self._stopping.set()
        for thread in self._threads:
            thread.join()
        self._threads = []

    def _loop(self) -> None:
        while not self._stopping.is_set():
            try:
                _, _, subject_id, job_id = self._wakeups.get(timeout=POLL_SECONDS)
            except queue.Empty:
                continue
            self._run(subject_id, job_id)

    def _subject_ids(self) -> list[str]:
        return [entry.subject_id for entry in RegistryFile(self.settings.home).subjects()]

    def _has_state(self, state: JobState) -> bool:
        for subject_id in self._subject_ids():
            conn = open_subject(self.settings.home, subject_id)
            try:
                if conn.execute("SELECT 1 FROM job WHERE state = ? LIMIT 1", (state,)).fetchone():
                    return True
            finally:
                conn.close()
        return False

    def _queued(self) -> list[tuple[str, str, str]]:
        found: list[tuple[str, str, str]] = []
        for subject_id in self._subject_ids():
            conn = open_subject(self.settings.home, subject_id)
            try:
                rows = conn.execute(
                    "SELECT id, kind FROM job WHERE state = ? ORDER BY created_at, rowid", (JobState.QUEUED,)
                ).fetchall()
            finally:
                conn.close()
            found = [*found, *((subject_id, row["id"], row["kind"]) for row in rows)]
        return sorted(found, key=lambda entry: priority_of(entry[2]))

    def _run(self, subject_id: str, job_id: str) -> int:
        conn = open_subject(self.settings.home, subject_id)
        try:
            claimed = conn.execute(
                "UPDATE job SET state = ? WHERE id = ? AND state = ?", (JobState.RUNNING, job_id, JobState.QUEUED)
            ).rowcount
            conn.commit()
            if not claimed:
                return 0
            self._execute(conn, subject_id, job_id)
            return 1
        finally:
            conn.close()

    def _execute(self, conn: sqlite3.Connection, subject_id: str, job_id: str) -> None:
        row = conn.execute("SELECT kind, args_json FROM job WHERE id = ?", (job_id,)).fetchone()

        def report_progress(fraction: float) -> None:
            conn.execute("UPDATE job SET progress = ? WHERE id = ?", (min(max(fraction, 0.0), 1.0), job_id))
            conn.commit()

        try:
            handler = self._handlers.get(row["kind"])
            if handler is None:
                raise Invalid(code=ErrorCode.UNKNOWN_JOB_KIND, message=f"no handler for job kind {row['kind']}")
            result = handler(conn, json.loads(row["args_json"]), report_progress)
        except Exception as exc:
            conn.rollback()
            LOGGER.exception("job failed", extra={"job_id": job_id, "subject_id": subject_id, "kind": row["kind"]})
            conn.execute(
                "UPDATE job SET state = ?, error_json = ?, ended_at = ? WHERE id = ?",
                (JobState.FAILED, json.dumps(_error_of(exc)), clock.now().isoformat(), job_id),
            )
            conn.commit()
            return
        conn.execute(
            "UPDATE job SET state = ?, progress = ?, result_json = ?, ended_at = ? WHERE id = ?",
            (JobState.DONE, DONE_PROGRESS, json.dumps(result), clock.now().isoformat(), job_id),
        )
        conn.commit()
