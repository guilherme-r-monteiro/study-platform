import json
import sqlite3
from dataclasses import dataclass
from typing import Literal

IDEA_TEXT_LIMIT = 300

IdeaSource = Literal["card", "passages"]


@dataclass(frozen=True)
class IdeaUnit:
    index: int
    text: str
    passage_ids: tuple[str, ...]


def cut_at_word(text: str, limit: int = IDEA_TEXT_LIMIT) -> str:
    stripped = text.strip()
    if len(stripped) <= limit:
        return stripped
    head = stripped[:limit]
    if stripped[limit].isspace():
        return head
    return head.rpartition(" ")[0] or head


def _card_units(conn: sqlite3.Connection, unit_id: str) -> list[IdeaUnit]:
    row = conn.execute(
        "SELECT idea_units_json FROM unit_card WHERE unit_id = ? ORDER BY written_at DESC, rowid DESC LIMIT 1",
        (unit_id,),
    ).fetchone()
    entries = json.loads(row["idea_units_json"]) if row else []
    return [
        IdeaUnit(index, entry["text"], tuple(citation["passage_id"] for citation in entry.get("citations", [])))
        for index, entry in enumerate(entries)
    ]


def _passage_units(conn: sqlite3.Connection, unit_id: str) -> list[IdeaUnit]:
    rows = conn.execute("SELECT id, text FROM passage WHERE unit_id = ? ORDER BY ordinal", (unit_id,)).fetchall()
    return [IdeaUnit(index, cut_at_word(row["text"]), (row["id"],)) for index, row in enumerate(rows)]


def idea_units(conn: sqlite3.Connection, unit_id: str) -> tuple[list[IdeaUnit], IdeaSource]:
    from_card = _card_units(conn, unit_id)
    if from_card:
        return from_card, "card"
    return _passage_units(conn, unit_id), "passages"
