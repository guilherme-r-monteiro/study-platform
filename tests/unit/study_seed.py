import sqlite3
from pathlib import Path

from organon.store.db import connect
from organon.store.migrations import migrate

PATH_ID = "p1"
SOURCE_ID = "src"
GRADED_AT = "2026-12-07T09:00:00-03:00"
STARTED = "2026-12-07T08:%02d:00-03:00"


def open_seeded(tmp_path: Path, units: tuple[str, ...] = ("u1", "u2")) -> sqlite3.Connection:
    conn = connect(tmp_path / "subject.sqlite")
    migrate(conn, tmp_path)
    conn.execute("INSERT INTO source (id, title, type, language, entered_at) VALUES (?, 'S', 'text', 'es', '2026-12-01')", (SOURCE_ID,))
    conn.execute("INSERT INTO path (id, title, current_version) VALUES (?, 'P', 1)", (PATH_ID,))
    for ordinal, unit_id in enumerate(units):
        conn.execute(
            "INSERT INTO unit (id, source_id, ordinal, title, structure_origin, locator_start_json, locator_end_json,"
            " words, is_leaf) VALUES (?, ?, ?, ?, 'heading', '{}', '{}', 400, 1)",
            (unit_id, SOURCE_ID, ordinal, unit_id),
        )
        conn.execute("INSERT INTO path_unit (path_id, version, ordinal, unit_id) VALUES (?, 1, ?, ?)", (PATH_ID, ordinal, unit_id))
    conn.commit()
    return conn


def add_item(conn: sqlite3.Connection, item_id: str, unit_id: str, status: str = "active") -> None:
    conn.execute(
        "INSERT INTO item (id, path_id, unit_id, type_id, type_major, body_json, answer_json, media_json, origin,"
        " version, status, created_at) VALUES (?, ?, ?, 'flashcard', 1, '{}', '{}', '[]', 'agent', 1, ?, '2026-12-01')",
        (item_id, PATH_ID, unit_id, status),
    )


def add_answer(
    conn: sqlite3.Connection, input_id: str, item_id: str, unit_id: str, context: str, rating: int,
    minute: int = 0, grader: str = "rule",
) -> None:
    conn.execute(
        "INSERT INTO input (id, session_id, item_id, unit_id, kind, context, content_json, started_at, seconds)"
        " VALUES (?, NULL, ?, ?, 'answer', ?, '{}', ?, 5)",
        (input_id, item_id, unit_id, context, STARTED % minute),
    )
    add_grade(conn, input_id, rating, grader)


def add_grade(conn: sqlite3.Connection, input_id: str, rating: int, grader: str) -> None:
    conn.execute(
        "INSERT INTO grade (id, input_id, grader, score, rating, feedback, graded_at) VALUES (?, ?, ?, 0, ?, '', ?)",
        (f"g-{input_id}-{grader}", input_id, grader, rating, GRADED_AT),
    )
