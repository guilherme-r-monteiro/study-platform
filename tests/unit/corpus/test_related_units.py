import json
import sqlite3
from pathlib import Path

from organon.corpus.index import index_source
from organon.corpus.search import related_units
from organon.store.db import open_subject
from organon.store.subjects import create_subject

ENTERED_AT = "2026-12-07T10:00:00+00:00"
KNIGHT = "caballero andante armas caballo rocinante aventuras molinos gigantes"
VILLAGE = "lugar mancha hidalgo lanza astillero adarga antigua galgo corredor"
KITCHEN = "olla vaca carnero salpicón duelos quebrantos sábados lantejas viernes"


def add_source(conn: sqlite3.Connection, source_id: str, title: str, leaves: list[tuple[str, str]]) -> None:
    conn.execute(
        "INSERT INTO source (id, title, type, language, entered_at) VALUES (?, ?, 'text', 'es', ?)",
        (source_id, title, ENTERED_AT),
    )
    for ordinal, (unit_id, text) in enumerate(leaves):
        locator = json.dumps({"line_start": ordinal + 1, "line_end": ordinal + 1})
        conn.execute(
            "INSERT INTO unit (id, source_id, parent_id, ordinal, title, structure_origin, locator_start_json,"
            " locator_end_json, words, is_leaf) VALUES (?, ?, NULL, ?, ?, 'heading', ?, ?, ?, 1)",
            (unit_id, source_id, ordinal, unit_id, locator, locator, len(text.split())),
        )
        conn.execute(
            "INSERT INTO passage (id, unit_id, ordinal, text, locator_json) VALUES (?, ?, 0, ?, ?)",
            (f"p-{unit_id}", unit_id, text, locator),
        )
    conn.commit()
    index_source(conn, source_id)


def test_only_other_sources_and_descending(home: Path) -> None:
    conn = open_subject(home, create_subject(home, "Spanish", "es"))
    add_source(conn, "src-a", "Quijote", [("a1", VILLAGE), ("a2", KITCHEN)])
    add_source(conn, "src-b", "Copia", [("b1", f"{VILLAGE} {KNIGHT}"), ("b2", KNIGHT), ("b3", KITCHEN)])
    units = related_units(conn, "a1", 5)
    assert [unit.source_id for unit in units] == ["src-b"] * 3
    assert units[0].unit_id == "b1"
    scores = [unit.score for unit in units]
    assert scores == sorted(scores, reverse=True)
    assert all(unit.origin == "guess" for unit in units)
