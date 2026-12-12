import json
import sqlite3
from datetime import datetime, timedelta, timezone

import fsrs
from fastapi.testclient import TestClient

from organon.api.registry import OpContext
from organon.engine import params, scheduler
from organon.engine.param_fit import FitReason
from organon.jobs import param_jobs
from organon.jobs.runner import queue_job
from organon.settings import Settings
from organon.store.db import open_subject
from tests.integration.corpus_api import call
from tests.integration.session_seeds import SESSION_NOW, seed_path_items, seed_session
from tests.review_seed import add_reviews

NOW = datetime(2026, 12, 7, 9, 0, tzinfo=timezone(timedelta(hours=-3)))
MIN_REVIEWS = 1000
FIT_PARAMS = "fit_params"


def context_of(client: TestClient) -> OpContext:
    return client.app.state.context


def fit_jobs(conn: sqlite3.Connection) -> int:
    return conn.execute("SELECT count(*) FROM job WHERE kind = ?", (FIT_PARAMS,)).fetchone()[0]


def store_fit(conn: sqlite3.Connection, fitted_at: datetime, values: list[float]) -> None:
    conn.execute(
        "INSERT INTO fsrs_params (params_json, fitted_at, review_count) VALUES (?, ?, ?)",
        (json.dumps(values), fitted_at.isoformat(), MIN_REVIEWS),
    )
    conn.commit()


def test_job_submitted_when_due(client: TestClient, test_settings: Settings) -> None:
    seeded = seed_path_items(client)
    runner = context_of(client).runner
    conn = open_subject(test_settings.home, seeded.subject_id)
    add_reviews(conn, seeded.item_ids, MIN_REVIEWS)
    job_id = param_jobs.check_subject(test_settings, runner, seeded.subject_id, NOW)
    assert job_id is not None
    assert runner.wait(job_id, timeout_s=30).state == "done"
    store_fit(conn, NOW - timedelta(days=10), list(fsrs.Scheduler().parameters))
    assert param_jobs.check_subject(test_settings, runner, seeded.subject_id, NOW) is None
    assert fit_jobs(conn) == 1
    conn.execute("DELETE FROM fsrs_params")
    store_fit(conn, NOW - timedelta(days=40), list(fsrs.Scheduler().parameters))
    assert param_jobs.check_subject(test_settings, runner, seeded.subject_id, NOW) is not None


def test_no_second_job_while_one_is_queued(client: TestClient, test_settings: Settings) -> None:
    seeded = seed_path_items(client)
    conn = open_subject(test_settings.home, seeded.subject_id)
    add_reviews(conn, seeded.item_ids, MIN_REVIEWS)
    queue_job(conn, FIT_PARAMS, {})
    conn.commit()
    assert param_jobs.check_subject(test_settings, context_of(client).runner, seeded.subject_id, NOW) is None


def test_job_not_submitted_below_the_minimum(client: TestClient, test_settings: Settings) -> None:
    seeded = seed_path_items(client)
    conn = open_subject(test_settings.home, seeded.subject_id)
    add_reviews(conn, seeded.item_ids, MIN_REVIEWS - 1)
    assert param_jobs.check_subject(test_settings, context_of(client).runner, seeded.subject_id, NOW) is None


def test_scheduler_uses_fitted_params(client: TestClient, test_settings: Settings) -> None:
    seeded = seed_session(client)
    conn = open_subject(test_settings.home, seeded.subject_id)
    assert params.current_parameters(conn)[1] == "default"
    fitted = [value * 1.05 for value in fsrs.Scheduler().parameters]
    fitted[0] = 1.5
    store_fit(conn, NOW, fitted)
    assert params.current_parameters(conn) == (fitted, "fitted")
    today = call(client, "get_today", {"subject_id": seeded.subject_id, "device": "computer"})
    body = {"subject_id": seeded.subject_id, "session_id": today["session_id"], "item_id": seeded.item_ids[0],
            "context": "review", "content": {"rating": 3}, "started_at": SESSION_NOW, "seconds": 5}
    call(client, "submit_input", body)
    stored = conn.execute("SELECT stability FROM item_schedule WHERE item_id = ?", (seeded.item_ids[0],)).fetchone()
    now = datetime.fromisoformat(SESSION_NOW)
    expected = scheduler.review(None, 3, now, 0.90, None, parameters=fitted).stability
    default = scheduler.review(None, 3, now, 0.90, None).stability
    assert stored["stability"] == expected != default


def test_fit_operation_queues_one_job_and_reports_the_note(client: TestClient, test_settings: Settings) -> None:
    seeded = seed_path_items(client)
    body = {"subject_id": seeded.subject_id}
    job_id = call(client, "fit_parameters", body)["job_id"]
    assert context_of(client).runner.wait(job_id, timeout_s=30).result["reason"] == FitReason.TOO_FEW_REVIEWS
    shown = call(client, "get_fsrs_params", body)
    assert shown["source"] == "default" and shown["fitted_at"] is None and len(shown["params"]) == 21
    assert shown["note"] == {"reason": "too_few_reviews", "review_count": 0, "min_reviews": MIN_REVIEWS,
                             "install_command": None}
