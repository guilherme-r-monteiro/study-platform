import sqlite3
from dataclasses import dataclass
from datetime import date, datetime

from organon.engine.scheduler import CardState

ANSWER_SQL = """
SELECT i.id, i.item_id, i.unit_id, i.started_at, i.confidence, g.rating
FROM input i
JOIN grade g ON g.input_id = i.id AND g.grader <> 'agent'
JOIN item it ON it.id = i.item_id
WHERE it.path_id = :path AND i.context = 'test' AND it.status = 'active'
  AND NOT EXISTS (SELECT 1 FROM item_flag f WHERE f.item_id = it.id AND f.handled_at IS NULL)
ORDER BY i.started_at, i.id
"""

CARD_SQL = """
SELECT it.unit_id, s.fsrs_json, s.due, s.stability, s.difficulty, s.reps, s.lapses, s.last_review
FROM item_schedule s
JOIN item it ON it.id = s.item_id
WHERE it.path_id = :path AND it.status = 'active'
  AND NOT EXISTS (SELECT 1 FROM item_flag f WHERE f.item_id = it.id AND f.handled_at IS NULL)
"""


@dataclass(frozen=True)
class AnswerRow:
    input_id: str
    item_id: str
    unit_id: str
    started_at: datetime
    confidence: str | None
    rating: int


@dataclass(frozen=True)
class UnitCard:
    unit_id: str
    card: CardState


def answer_rows(conn: sqlite3.Connection, path_id: str) -> list[AnswerRow]:
    return [
        AnswerRow(r["id"], r["item_id"], r["unit_id"], datetime.fromisoformat(r["started_at"]), r["confidence"], r["rating"])
        for r in conn.execute(ANSWER_SQL, {"path": path_id})
    ]


def unit_cards(conn: sqlite3.Connection, path_id: str) -> list[UnitCard]:
    return [
        UnitCard(
            r["unit_id"],
            CardState(
                r["fsrs_json"],
                datetime.fromisoformat(r["due"]),
                r["stability"],
                r["difficulty"],
                r["reps"],
                r["lapses"],
                datetime.fromisoformat(r["last_review"]) if r["last_review"] else None,
            ),
        )
        for r in conn.execute(CARD_SQL, {"path": path_id})
    ]


def path_deadline(conn: sqlite3.Connection, path_id: str) -> date | None:
    row = conn.execute("SELECT deadline FROM path WHERE id = ?", (path_id,)).fetchone()
    return date.fromisoformat(row["deadline"]) if row and row["deadline"] else None
