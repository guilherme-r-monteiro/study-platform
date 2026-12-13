import sqlite3

from organon.progress.weak_points import weak_points
from tests.unit.study_seed import PATH_ID, add_answer, add_item, add_grade

LIMIT = 10


def _answers(conn: sqlite3.Connection, item_id: str, ratings: list[int], context: str = "review", unit: str = "u1") -> None:
    for number, rating in enumerate(ratings):
        add_answer(conn, f"{item_id}-{context}-{number}", item_id, unit, context, rating, minute=number)


def test_rank_by_wrong_then_answered(study_conn: sqlite3.Connection) -> None:
    for item_id in ("a", "b", "c"):
        add_item(study_conn, item_id, "u1")
    _answers(study_conn, "a", [1, 1, 3, 3, 3])
    _answers(study_conn, "b", [1, 1])
    _answers(study_conn, "c", [1, 1, 1])
    found = weak_points(study_conn, PATH_ID, None, LIMIT)
    assert [(p.item_id, p.wrong, p.answered) for p in found] == [("c", 3, 3), ("a", 2, 5), ("b", 2, 2)]


def test_pretest_agent_and_flagged_are_out(study_conn: sqlite3.Connection) -> None:
    for item_id in ("pre", "agent", "flagged", "retired", "kept"):
        add_item(study_conn, item_id, "u1", status="retired" if item_id == "retired" else "active")
    _answers(study_conn, "pre", [1, 1], context="pretest")
    _answers(study_conn, "agent", [3])
    add_grade(study_conn, "agent-review-0", 1, "agent")
    study_conn.execute("UPDATE grade SET rating = 3 WHERE input_id = 'agent-review-0' AND grader = 'rule'")
    _answers(study_conn, "flagged", [1])
    _answers(study_conn, "retired", [1])
    _answers(study_conn, "kept", [1])
    study_conn.execute("INSERT INTO item_flag (id, item_id, reason, flagged_at) VALUES ('f1', 'flagged', 'r', 'x')")
    study_conn.execute(
        "INSERT INTO item_flag (id, item_id, reason, flagged_at, handled_at, action) VALUES ('f2', 'kept', 'r', 'x', 'y', 'kept')"
    )
    assert [p.item_id for p in weak_points(study_conn, PATH_ID, None, LIMIT)] == ["kept"]


def test_unit_filter_and_limit(study_conn: sqlite3.Connection) -> None:
    add_item(study_conn, "a", "u1")
    add_item(study_conn, "b", "u2")
    add_item(study_conn, "c", "u2")
    _answers(study_conn, "a", [1])
    _answers(study_conn, "b", [1, 1], unit="u2")
    _answers(study_conn, "c", [1], unit="u2")
    assert [p.item_id for p in weak_points(study_conn, PATH_ID, "u2", LIMIT)] == ["b", "c"]
    assert [p.item_id for p in weak_points(study_conn, PATH_ID, None, 1)] == ["b"]
