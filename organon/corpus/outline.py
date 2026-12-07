import json
import sqlite3

from pydantic import BaseModel, JsonValue

from organon.corpus.structure import StructureOrigin

WORDS_PER_MINUTE = 200
SECONDS_PER_MINUTE = 60
MINUTES_DIGITS = 1

LIVE_UNITS_SQL = """
SELECT u.* FROM unit u JOIN source s ON s.id = u.source_id
WHERE u.retired_at IS NULL AND (? IS NULL OR u.source_id = ?)
ORDER BY s.rowid, u.ordinal
"""
CARD_SUMMARIES_SQL = "SELECT unit_id, summary FROM unit_card ORDER BY rowid"


class UnitNode(BaseModel):
    unit_id: str
    source_id: str
    parent_id: str | None
    ordinal: int
    title: str
    structure_origin: StructureOrigin
    locator_start: dict[str, JsonValue]
    locator_end: dict[str, JsonValue]
    words: int
    seconds: float | None
    minutes: float
    is_leaf: bool
    card_summary: str | None = None
    children: list["UnitNode"] = []


def minutes_of(words: int, seconds: float | None) -> float:
    if seconds is not None:
        return round(seconds / SECONDS_PER_MINUTE, MINUTES_DIGITS)
    return round(words / WORDS_PER_MINUTE, MINUTES_DIGITS)


def units_by_parent(
    conn: sqlite3.Connection, source_id: str | None
) -> dict[str | None, list[sqlite3.Row]]:
    grouped: dict[str | None, list[sqlite3.Row]] = {}
    for row in conn.execute(LIVE_UNITS_SQL, (source_id, source_id)).fetchall():
        grouped.setdefault(row["parent_id"], []).append(row)
    return grouped


def _node(
    row: sqlite3.Row,
    grouped: dict[str | None, list[sqlite3.Row]],
    depth: int,
    summaries: dict[str, str],
) -> UnitNode:
    children = (
        [_node(child, grouped, depth - 1, summaries) for child in grouped.get(row["id"], [])]
        if depth > 1
        else []
    )
    return UnitNode(
        unit_id=row["id"],
        source_id=row["source_id"],
        parent_id=row["parent_id"],
        ordinal=row["ordinal"],
        title=row["title"],
        structure_origin=StructureOrigin(row["structure_origin"]),
        locator_start=json.loads(row["locator_start_json"]),
        locator_end=json.loads(row["locator_end_json"]),
        words=row["words"],
        seconds=row["seconds"],
        minutes=minutes_of(row["words"], row["seconds"]),
        is_leaf=bool(row["is_leaf"]),
        card_summary=summaries.get(row["id"]),
        children=children,
    )


def get_outline(
    conn: sqlite3.Connection, source_id: str | None, depth: int, with_cards: bool
) -> list[UnitNode]:
    grouped = units_by_parent(conn, source_id)
    summaries = dict(conn.execute(CARD_SUMMARIES_SQL).fetchall()) if with_cards else {}
    return [_node(row, grouped, depth, summaries) for row in grouped.get(None, [])]
