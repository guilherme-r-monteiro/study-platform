import json
import sqlite3

from organon.errors import ErrorCode, OrganonError
from organon.jobs.runner import JobRunner, JobState
from organon.speech.jobs import SPEECH_JOB, plan_speech, speech_ready
from organon.store.db import subject_id_of

SPEECH_WAIT_S = 3600.0


class SpeechFailed(OrganonError):
    def __init__(self, failures: list[str]) -> None:
        super().__init__(ErrorCode.JOB_FAILED, f"speech is not ready: {'; '.join(failures)}")


def _session_scope(conn: sqlite3.Connection, prepared_session_ids: list[str]) -> tuple[list[str], list[str]]:
    rows = conn.execute(
        "SELECT items_json FROM prepared_session WHERE id IN (SELECT value FROM json_each(?))",
        (json.dumps(prepared_session_ids),),
    ).fetchall()
    entries = [entry for row in rows for entry in json.loads(row["items_json"])]
    item_ids = sorted({entry["item_id"] for entry in entries})
    unit_ids = sorted({entry["unit_id"] for entry in entries})
    return item_ids, unit_ids


def _narration_ids(conn: sqlite3.Connection, prepared_session_ids: list[str]) -> list[str]:
    item_ids, unit_ids = _session_scope(conn, prepared_session_ids)
    rows = conn.execute(
        "SELECT n.id FROM narration n WHERE n.item_id IN (SELECT value FROM json_each(?))"
        " OR (n.unit_id IN (SELECT value FROM json_each(?)) AND NOT EXISTS ("
        "   SELECT 1 FROM item i JOIN item_schedule s ON s.item_id = i.id WHERE i.unit_id = n.unit_id))"
        " ORDER BY n.rowid",
        (json.dumps(item_ids), json.dumps(unit_ids)),
    ).fetchall()
    return [row["id"] for row in rows]


def ensure_speech(conn: sqlite3.Connection, runner: JobRunner, prepared_session_ids: list[str]) -> list[str]:
    plans = [plan_speech(conn, runner.settings, id_) for id_ in _narration_ids(conn, prepared_session_ids)]
    ready = [plan for plan in plans if speech_ready(conn, runner.settings, plan.key)]
    for plan in ready:
        conn.execute("UPDATE narration SET speech_key = ? WHERE id = ?", (plan.key, plan.narration_id))
    conn.commit()
    subject_id = subject_id_of(conn)
    return [
        runner.submit(subject_id, SPEECH_JOB, {"narration_id": plan.narration_id})
        for plan in plans
        if plan not in ready
    ]


def make_speech_ready(conn: sqlite3.Connection, runner: JobRunner, prepared_session_ids: list[str]) -> list[str]:
    job_ids = ensure_speech(conn, runner, prepared_session_ids)
    records = runner.settle(subject_id_of(conn), job_ids, SPEECH_WAIT_S)
    failures = [
        f"{record.job_id} {record.state}: {record.error['message'] if record.error else 'not finished'}"
        for record in records
        if record.state != JobState.DONE
    ]
    if failures:
        raise SpeechFailed(failures)
    return job_ids
