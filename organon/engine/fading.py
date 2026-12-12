import json
import sqlite3
from collections import Counter

from organon.engine.grade.model import StepScore

CORRECT_SCORE = 1.0
DEFAULT_AFTER_CORRECT = 2


def hidden_solutions(step_history: list[StepScore], after_correct: int) -> set[str]:
    correct = Counter(step.step_id for step in step_history if step.step_id is not None and step.score == CORRECT_SCORE)
    return {step_id for step_id, count in correct.items() if count >= after_correct}


def stored_step_scores(conn: sqlite3.Connection, item_id: str) -> list[StepScore]:
    rows = conn.execute(
        "SELECT g.steps_json FROM grade g JOIN input i ON i.id = g.input_id"
        " WHERE i.item_id = ? AND g.steps_json IS NOT NULL ORDER BY i.rowid",
        (item_id,),
    ).fetchall()
    return [StepScore.model_validate(entry) for row in rows for entry in json.loads(row["steps_json"])]
