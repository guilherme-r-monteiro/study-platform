import sqlite3
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from organon.errors import ErrorCode, Invalid
from organon.items import bank
from organon.items.validate import ItemIn, validate_items
from organon.paths import service
from organon.plugins.builtin import register_builtins
from organon.plugins.index_file import REPOSITORY_ROOT, PluginIndex
from organon.store.db import connect
from organon.store.migrations import migrate

PATH_ID = "spanish-travel"
PASSAGE = "En un lugar de la Mancha, de cuyo nombre no quiero acordarme."
QUOTE = "En un lugar de la Mancha"
BAD_QUOTE = "En un lugar de la Castilla"
WEEK = {day: 30 for day in ("mon", "tue", "wed", "thu", "fri", "sat", "sun")}


@pytest.fixture
def conn(tmp_path: Path, home: Path) -> Iterator[sqlite3.Connection]:
    register_builtins(PluginIndex(home), REPOSITORY_ROOT)
    database = connect(tmp_path / "subject.sqlite")
    migrate(database, tmp_path)
    database.executemany(
        "INSERT INTO source (id, title, type, language, entered_at) VALUES (?, 'S', 'text', 'es', '2026-12-01')",
        [("src",), ("other",)],
    )
    database.executemany(
        "INSERT INTO unit (id, source_id, ordinal, title, structure_origin, locator_start_json, locator_end_json,"
        " words, is_leaf) VALUES (?, ?, ?, ?, 'heading', '{}', '{}', 400, ?)",
        [
            ("u-parent", "src", 0, "parent", 0),
            ("u-a", "src", 1, "a", 1),
            ("u-b", "src", 2, "b", 1),
            ("u-far", "other", 0, "far", 1),
        ],
    )
    database.executemany(
        "INSERT INTO passage (id, unit_id, ordinal, text, locator_json, ocr) VALUES (?, ?, 0, ?, '{}', 0)",
        [("p-a", "u-a", PASSAGE), ("p-b", "u-b", PASSAGE), ("p-far", "u-far", PASSAGE)],
    )
    database.commit()
    service.put_path(
        database,
        {
            "schema_version": 1,
            "id": PATH_ID,
            "title": "Spanish",
            "goal": "travel",
            "time_target": {"valid_from": "2026-12-01", "minutes": WEEK},
            "units": ["u-a"],
        },
        None,
    )
    database.commit()
    yield database
    database.close()


def _item(**changes: Any) -> ItemIn:
    base = {
        "type": "flashcard@1",
        "unit_id": "u-a",
        "body": {"front": "A"},
        "answer": {"back": "B"},
        "citations": [{"passage_id": "p-a", "quote": QUOTE}],
    }
    return ItemIn.model_validate(base | changes)


def _failures(conn: sqlite3.Connection, *items: ItemIn) -> list[tuple[str | None, str]]:
    return [(error.field, error.code) for error in validate_items(conn, PATH_ID, list(items))]


def test_valid_item_has_no_failure(conn: sqlite3.Connection) -> None:
    assert _failures(conn, _item(), _item(citations=[{"passage_id": "p-b", "quote": QUOTE}])) == []


def test_wrong_quote_gives_citation_mismatch_with_field(conn: sqlite3.Connection) -> None:
    item = _item(citations=[{"passage_id": "p-a", "quote": BAD_QUOTE}])
    assert _failures(conn, item) == [("items[0].citations[0].quote", "citation_mismatch")]


def test_type_not_enabled(conn: sqlite3.Connection) -> None:
    item = _item(type="code-exercise@1", body={}, answer={})
    assert _failures(conn, item) == [("items[0].type", "item_type_not_enabled")]


def test_body_schema_violation_field(conn: sqlite3.Connection) -> None:
    item = _item(type="choice@1", body={"prompt": "x"}, answer={"correct": [0]})
    assert _failures(conn, item) == [("items[0].body", "schema_violation")]
    nested = _item(type="choice@1", body={"prompt": "x", "options": ["a", ""]}, answer={"correct": [0]})
    assert _failures(conn, nested) == [("items[0].body.options[1]", "schema_violation")]


def test_unit_and_passage_checks(conn: sqlite3.Connection) -> None:
    assert _failures(
        conn,
        _item(unit_id="u-none"),
        _item(unit_id="u-parent"),
        _item(unit_id="u-b"),
        _item(citations=[{"passage_id": "p-far", "quote": QUOTE}, {"passage_id": "p-none", "quote": QUOTE}]),
    ) == [
        ("items[0].unit_id", "unknown_unit"),
        ("items[1].unit_id", "not_leaf_unit"),
        ("items[2].unit_id", "unit_not_in_path"),
        ("items[3].citations[0].passage_id", "unknown_passage"),
        ("items[3].citations[1].passage_id", "unknown_passage"),
    ]


@pytest.mark.parametrize(("unit_ids", "status"), [(("u-none",), 404), (("u-none", "u-parent"), 422)])
def test_response_status(conn: sqlite3.Connection, unit_ids: tuple[str, ...], status: int) -> None:
    with pytest.raises(bank.ItemsRejected) as rejected:
        bank.add_items(conn, PATH_ID, [_item(unit_id=unit_id) for unit_id in unit_ids])
    assert rejected.value.status == status


def test_all_failures_listed(conn: sqlite3.Connection) -> None:
    items = [_item(), _item(unit_id="u-parent"), _item(citations=[{"passage_id": "p-a", "quote": BAD_QUOTE}])]
    with pytest.raises(bank.ItemsRejected) as rejected:
        bank.add_items(conn, PATH_ID, items)
    assert [entry.field for entry in rejected.value.entries()] == [
        "items[1].unit_id",
        "items[2].citations[0].quote",
    ]
    assert conn.execute("SELECT count(*) FROM item").fetchone()[0] == 0


def test_choice_answer_names_existing_option(conn: sqlite3.Connection) -> None:
    body = {"prompt": "x", "options": ["a", "b"]}
    assert _failures(conn, _item(type="choice@1", body=body, answer={"correct": [1]})) == []
    item = _item(type="choice@1", body=body, answer={"correct": [0, 2]})
    assert _failures(conn, item) == [("items[0].answer.correct[1]", "schema_violation")]


@pytest.mark.parametrize("cursor", ["²", "9" * 30, str(2**63)])
def test_bad_page_cursor_is_a_typed_error(cursor: str) -> None:
    with pytest.raises(Invalid) as rejected:
        bank._after(cursor)
    assert rejected.value.code == ErrorCode.INVALID_CURSOR
