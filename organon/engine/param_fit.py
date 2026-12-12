import json
import sqlite3
from datetime import datetime

import fsrs
from pydantic import BaseModel

from organon.engine import params
from organon.engine.params import FitReason, FitSource


class FitResult(BaseModel):
    source: FitSource
    params: list[float]
    review_count: int
    reason: FitReason | None = None


def optimizer_available() -> bool:
    try:
        import fsrs.optimizer  # noqa: F401
        import torch  # noqa: F401
    except (ImportError, OSError):
        return False
    return True


def optimize(logs: list[fsrs.ReviewLog]) -> list[float]:
    from fsrs.optimizer import Optimizer

    return [float(value) for value in Optimizer(logs).compute_optimal_parameters()]


def _kept(conn: sqlite3.Connection, count: int, reason: FitReason) -> FitResult:
    values, source = params.current_parameters(conn)
    return FitResult(source=FitSource(source), params=values, review_count=count, reason=reason)


def fit(conn: sqlite3.Connection, now: datetime) -> FitResult:
    logs = params.review_logs(conn)
    count = len(logs)
    if count < params.min_reviews(conn):
        return _kept(conn, count, FitReason.TOO_FEW_REVIEWS)
    if not optimizer_available():
        return _kept(conn, count, FitReason.OPTIMIZER_NOT_INSTALLED)
    fitted = optimize(logs)
    conn.execute(
        "INSERT INTO fsrs_params (params_json, fitted_at, review_count) VALUES (?, ?, ?)",
        (json.dumps(fitted), now.isoformat(), count),
    )
    return FitResult(source=FitSource.FITTED, params=fitted, review_count=count)
