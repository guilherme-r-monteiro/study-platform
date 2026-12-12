import json
from pathlib import Path

from organon.engine.idea_units import cut_at_word, idea_units
from tests.unit.study_seed import open_seeded

LONG_TEXT = "palabra " * 60


def _passage(conn, passage_id: str, unit_id: str, ordinal: int, text: str) -> None:
    conn.execute(
        "INSERT INTO passage (id, unit_id, ordinal, text, locator_json) VALUES (?, ?, ?, ?, '{}')",
        (passage_id, unit_id, ordinal, text),
    )


def test_card_idea_units_win(tmp_path: Path) -> None:
    conn = open_seeded(tmp_path)
    _passage(conn, "pa1", "u1", 0, "uno")
    ideas = [{"text": "Idea A", "citations": [{"passage_id": "pa1", "quote": "uno"}]}, {"text": "Idea B", "citations": []}]
    conn.execute(
        "INSERT INTO unit_card (id, unit_id, summary, key_terms_json, prerequisites_json, idea_units_json, author,"
        " written_at) VALUES ('c1', 'u1', 's', '[]', '[]', ?, 'agent', '2026-12-01')",
        (json.dumps(ideas),),
    )
    units, source = idea_units(conn, "u1")
    assert source == "card"
    assert [(u.index, u.text, u.passage_ids) for u in units] == [(0, "Idea A", ("pa1",)), (1, "Idea B", ())]


def test_passages_without_card(tmp_path: Path) -> None:
    conn = open_seeded(tmp_path)
    _passage(conn, "pa1", "u1", 0, "uno")
    _passage(conn, "pa2", "u1", 1, LONG_TEXT)
    units, source = idea_units(conn, "u1")
    assert source == "passages"
    assert [u.passage_ids for u in units] == [("pa1",), ("pa2",)]
    assert len(units[1].text) <= 300 and units[1].text.endswith("palabra")


def test_cut_keeps_short_text() -> None:
    assert cut_at_word("hola mundo") == "hola mundo"
