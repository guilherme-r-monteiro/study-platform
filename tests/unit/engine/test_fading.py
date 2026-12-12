import json
import sqlite3

from organon.engine.fading import hidden_solutions, stored_step_scores
from organon.engine.grade.model import StepScore

SCHEMA = """
CREATE TABLE input (id TEXT PRIMARY KEY, item_id TEXT NOT NULL, context TEXT NOT NULL);
CREATE TABLE grade (id TEXT PRIMARY KEY, input_id TEXT NOT NULL, steps_json TEXT);
"""


def _score(step_id: str, score: float) -> StepScore:
    return StepScore(step=1, step_id=step_id, score=score)


def _store(conn: sqlite3.Connection, item_id: str, context: str, scores: dict[str, float] | None) -> None:
    input_id = f"in-{conn.execute('SELECT COUNT(*) FROM input').fetchone()[0]}"
    conn.execute("INSERT INTO input VALUES (?, ?, ?)", (input_id, item_id, context))
    steps = None if scores is None else json.dumps([{"step": 1, "step_id": key, "score": value} for key, value in scores.items()])
    conn.execute("INSERT INTO grade VALUES (?, ?, ?)", (f"g-{input_id}", input_id, steps))


def _database() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


def test_hidden_after_two_correct() -> None:
    history = [_score("s1", 1.0), _score("s1", 1.0), _score("s2", 1.0), _score("s2", 0.0)]
    assert hidden_solutions(history, 2) == {"s1"}


def test_configured_count() -> None:
    history = [_score("s1", 1.0), _score("s1", 1.0)]
    assert hidden_solutions(history, 3) == set()
    assert hidden_solutions([*history, _score("s1", 1.0)], 3) == {"s1"}


def test_partial_scores_do_not_count() -> None:
    assert hidden_solutions([_score("s1", 0.9), _score("s1", 0.9)], 2) == set()


def test_scores_without_step_id_are_ignored() -> None:
    assert hidden_solutions([StepScore(step=1, score=1.0), StepScore(step=1, score=1.0)], 2) == set()


def test_all_contexts_count() -> None:
    conn = _database()
    _store(conn, "item-1", "pretest", {"s1": 1.0})
    _store(conn, "item-1", "review", {"s1": 1.0, "s2": 0.0})
    _store(conn, "item-2", "practice", {"s1": 1.0})
    _store(conn, "item-1", "review", None)
    history = stored_step_scores(conn, "item-1")
    assert len(history) == 3
    assert hidden_solutions(history, 2) == {"s1"}
