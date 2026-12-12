import logging
import sqlite3
import threading
from datetime import datetime, timedelta
from typing import Any

from pydantic import JsonValue

from organon import clock
from organon.engine import params
from organon.engine.param_fit import FitResult, fit
from organon.engine.params import FitSource, StoredNote
from organon.errors import OrganonError
from organon.jobs.runner import JobRunner, JobState, ProgressReporter
from organon.settings import Settings
from organon.store.paths import path_database
from organon.store.registry_file import RegistryFile

FIT_PARAMS_JOB = "fit_params"
CHECK_SECONDS = 3600.0

LOGGER = logging.getLogger(__name__)


def _store_note(conn: sqlite3.Connection, result: FitResult, at: datetime) -> None:
    note = StoredNote(
        reason=result.reason, review_count=result.review_count, min_reviews=params.min_reviews(conn)
    )
    conn.execute(
        "INSERT INTO param (key, value_json, changed_at) VALUES (?, ?, ?)"
        " ON CONFLICT (key) DO UPDATE SET value_json = excluded.value_json, changed_at = excluded.changed_at",
        (params.FIT_NOTE_KEY, note.model_dump_json(), at.isoformat()),
    )


def fit_params_job(conn: sqlite3.Connection, args: Any, progress: ProgressReporter) -> JsonValue:
    now = clock.now()
    result = fit(conn, now)
    if result.source == FitSource.FITTED and result.reason is None:
        conn.execute("DELETE FROM param WHERE key = ?", (params.FIT_NOTE_KEY,))
    else:
        _store_note(conn, result, now)
    conn.commit()
    return result.model_dump(mode="json")


def queued_fit_job(conn: sqlite3.Connection) -> str | None:
    row = conn.execute(
        "SELECT id FROM job WHERE kind = ? AND state = ? ORDER BY created_at, rowid LIMIT 1",
        (FIT_PARAMS_JOB, JobState.QUEUED),
    ).fetchone()
    return None if row is None else row["id"]


def _due(conn: sqlite3.Connection, now: datetime) -> bool:
    if params.review_count(conn) < params.min_reviews(conn):
        return False
    newest = params.newest_fit(conn)
    return newest is None or now - newest[0] >= timedelta(days=params.refit_days(conn))


def check_subject(settings: Settings, runner: JobRunner, subject_id: str, now: datetime) -> str | None:
    with path_database(settings.home, subject_id) as conn:
        if queued_fit_job(conn) is not None or not _due(conn, now):
            return None
    return runner.submit(subject_id, FIT_PARAMS_JOB, {})


class ParamFitTimer:
    def __init__(self, settings: Settings, runner: JobRunner) -> None:
        self._settings = settings
        self._runner = runner
        self._stopping = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self._settings.test_mode:
            return
        self._stopping.clear()
        self._thread = threading.Thread(target=self._loop, name="organon-param-fit-timer", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stopping.set()
        if self._thread is not None:
            self._thread.join()
        self._thread = None

    def check_all(self) -> list[str]:
        submitted: list[str] = []
        for entry in RegistryFile(self._settings.home).subjects():
            job_id = self._check(entry.subject_id)
            if job_id is not None:
                submitted = [*submitted, job_id]
        return submitted

    def _check(self, subject_id: str) -> str | None:
        try:
            return check_subject(self._settings, self._runner, subject_id, clock.now())
        except OrganonError:
            return None
        except Exception:
            LOGGER.exception("parameter fit check failed", extra={"subject_id": subject_id})
            return None

    def _loop(self) -> None:
        while True:
            self.check_all()
            if self._stopping.wait(CHECK_SECONDS):
                return
