import sqlite3
from datetime import datetime, timedelta, timezone

REVIEW_COUNT_STEP_DAYS = 1
SEED_ZONE = timezone(timedelta(hours=-3))
SEED_START = datetime(2026, 10, 1, 9, 0, tzinfo=SEED_ZONE)
SEED_SECONDS = 5.0
SEED_RATINGS = (3, 3, 1, 4)


def add_review(
    conn: sqlite3.Connection,
    item_id: str,
    at: datetime,
    rating: int,
    *,
    context: str = "review",
    grader: str = "rule",
    seconds: float = SEED_SECONDS,
) -> str:
    input_id = f"in-{conn.execute('SELECT count(*) FROM input').fetchone()[0]:08d}"
    conn.execute(
        "INSERT INTO input (id, session_id, item_id, unit_id, kind, context, content_json, started_at, seconds)"
        " VALUES (?, NULL, ?, 'u-1', 'answer', ?, '{}', ?, ?)",
        (input_id, item_id, context, at.isoformat(), seconds),
    )
    add_grade(conn, input_id, rating, grader, at)
    return input_id


def add_grade(conn: sqlite3.Connection, input_id: str, rating: int, grader: str, at: datetime) -> None:
    grade_id = f"g-{conn.execute('SELECT count(*) FROM grade').fetchone()[0]:08d}"
    conn.execute(
        "INSERT INTO grade (id, input_id, grader, score, rating, feedback, graded_at) VALUES (?, ?, ?, 1.0, ?, '', ?)",
        (grade_id, input_id, grader, rating, at.isoformat()),
    )


def add_reviews(conn: sqlite3.Connection, item_ids: list[str], count: int) -> None:
    for number in range(count):
        item_id = item_ids[number % len(item_ids)]
        at = SEED_START + timedelta(days=REVIEW_COUNT_STEP_DAYS * (number // len(item_ids)), seconds=number)
        add_review(conn, item_id, at, SEED_RATINGS[number % len(SEED_RATINGS)])
    conn.commit()
