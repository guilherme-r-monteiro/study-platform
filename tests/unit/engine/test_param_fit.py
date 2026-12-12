import sqlite3
from datetime import datetime, timedelta, timezone

import fsrs
import pytest

from organon.engine import param_fit, params
from organon.engine.param_fit import FitReason, FitSource, fit
from organon.settings import Settings
from organon.store.db import open_subject
from organon.store.subjects import create_subject
from tests.review_seed import SEED_START, add_grade, add_review, add_reviews

NOW = datetime(2026, 12, 7, 8, 0, tzinfo=timezone(timedelta(hours=-3)))
MIN_REVIEWS = 1000
PARAMETER_COUNT = 21
ITEM_IDS = [f"it-{number:02d}" for number in range(50)]


@pytest.fixture
def conn(settings: Settings) -> sqlite3.Connection:
    subject_id = create_subject(settings.home, "Spanish", "es")
    opened = open_subject(settings.home, subject_id)
    opened.execute("PRAGMA foreign_keys = OFF")
    return opened


def default_parameters() -> list[float]:
    return list(fsrs.Scheduler().parameters)


def fit_rows(conn: sqlite3.Connection) -> int:
    return conn.execute("SELECT count(*) FROM fsrs_params").fetchone()[0]


def test_too_few_reviews_keeps_defaults(conn: sqlite3.Connection) -> None:
    add_reviews(conn, ITEM_IDS, MIN_REVIEWS - 1)
    result = fit(conn, NOW)
    assert result.source == FitSource.DEFAULT
    assert result.reason == FitReason.TOO_FEW_REVIEWS
    assert result.review_count == MIN_REVIEWS - 1
    assert result.params == default_parameters()
    assert fit_rows(conn) == 0


def test_missing_optimizer_keeps_defaults(conn: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(param_fit, "optimizer_available", lambda: False)
    add_reviews(conn, ITEM_IDS, MIN_REVIEWS)
    result = fit(conn, NOW)
    assert result.source == FitSource.DEFAULT
    assert result.reason == FitReason.OPTIMIZER_NOT_INSTALLED
    assert result.review_count == MIN_REVIEWS
    assert fit_rows(conn) == 0


def test_fit_stores_one_row_with_the_optimizer_result(conn: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch) -> None:
    fitted = [value + 0.01 for value in default_parameters()]
    monkeypatch.setattr(param_fit, "optimizer_available", lambda: True)
    monkeypatch.setattr(param_fit, "optimize", lambda logs: fitted)
    add_reviews(conn, ITEM_IDS, MIN_REVIEWS)
    result = fit(conn, NOW)
    assert (result.source, result.reason, result.review_count) == (FitSource.FITTED, None, MIN_REVIEWS)
    assert result.params == fitted
    row = conn.execute("SELECT params_json, fitted_at, review_count FROM fsrs_params").fetchone()
    assert row["fitted_at"] == NOW.isoformat() and row["review_count"] == MIN_REVIEWS
    assert params.current_parameters(conn) == (fitted, "fitted")


def test_agent_grades_and_pretests_are_not_logs(conn: sqlite3.Connection) -> None:
    add_review(conn, "it-00", SEED_START, 3)
    add_review(conn, "it-01", SEED_START + timedelta(seconds=1), 2, context="test")
    add_review(conn, "it-02", SEED_START + timedelta(seconds=2), 3, context="pretest")
    add_review(conn, "it-03", SEED_START + timedelta(seconds=3), 3, context="practice")
    add_review(conn, "it-04", SEED_START + timedelta(seconds=4), 4, grader="agent")
    both = add_review(conn, "it-05", SEED_START + timedelta(seconds=5), 1, grader="agent")
    add_grade(conn, both, 3, "rule", SEED_START + timedelta(seconds=6))
    logs = params.review_logs(conn)
    assert [(log.rating, log.review_duration) for log in logs] == [(3, 5000), (2, 5000), (3, 5000)]
    assert [log.review_datetime for log in logs] == sorted(log.review_datetime for log in logs)


def test_logs_are_in_time_order(conn: sqlite3.Connection) -> None:
    add_review(conn, "it-00", SEED_START + timedelta(days=2), 3)
    add_review(conn, "it-01", SEED_START, 1)
    add_review(conn, "it-02", SEED_START + timedelta(days=1), 4)
    assert [int(log.rating) for log in params.review_logs(conn)] == [1, 4, 3]


def test_card_ids_are_stable(conn: sqlite3.Connection) -> None:
    for number, item_id in enumerate(["it-09", "it-02", "it-02", "it-07"]):
        add_review(conn, item_id, SEED_START + timedelta(seconds=number), 3)
    first = [log.card_id for log in params.review_logs(conn)]
    second = [log.card_id for log in params.review_logs(conn)]
    assert first == second == [2, 0, 0, 1]


def test_no_row_gives_the_default_parameters(conn: sqlite3.Connection) -> None:
    assert params.current_parameters(conn) == (default_parameters(), "default")
    assert len(default_parameters()) == PARAMETER_COUNT
