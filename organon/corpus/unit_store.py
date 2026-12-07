import hashlib
import json
import sqlite3

from organon import clock
from organon.corpus.structure import Figure, Node, Passage, StructureOrigin, UnitTree
from organon.errors import ErrorCode, NotFound

FIGURE_ID_PREFIX = "f-"
FIGURE_ID_HEX = 16

UNIT_UPSERT = """
INSERT INTO unit (id, source_id, parent_id, ordinal, title, structure_origin, locator_start_json, locator_end_json,
                  words, seconds, is_leaf, retired_at)
VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL)
ON CONFLICT (id) DO UPDATE SET
  source_id = excluded.source_id, parent_id = excluded.parent_id, ordinal = excluded.ordinal, title = excluded.title,
  structure_origin = excluded.structure_origin, locator_start_json = excluded.locator_start_json,
  locator_end_json = excluded.locator_end_json, words = excluded.words, seconds = excluded.seconds,
  is_leaf = excluded.is_leaf, retired_at = NULL
"""


def require_source(conn: sqlite3.Connection, source_id: str) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM source WHERE id = ?", (source_id,)).fetchone()
    if row is None:
        raise NotFound(ErrorCode.UNKNOWN_SOURCE, f"no source {source_id}", "source_id")
    return row


def live_unit(conn: sqlite3.Connection, unit_id: str) -> sqlite3.Row:
    row = conn.execute(
        "SELECT * FROM unit WHERE id = ? AND retired_at IS NULL", (unit_id,)
    ).fetchone()
    if row is None:
        raise NotFound(ErrorCode.UNKNOWN_UNIT, f"no unit {unit_id}", "unit_id")
    return row


def _passages(conn: sqlite3.Connection, unit_id: str) -> tuple[Passage, ...]:
    rows = conn.execute(
        "SELECT * FROM passage WHERE unit_id = ? ORDER BY ordinal", (unit_id,)
    ).fetchall()
    return tuple(
        Passage(
            row["text"],
            json.loads(row["locator_json"]),
            bool(row["ocr"]),
            row["id"],
        )
        for row in rows
    )


def _figures(conn: sqlite3.Connection, unit_id: str) -> tuple[Figure, ...]:
    rows = conn.execute(
        "SELECT * FROM figure WHERE unit_id = ? ORDER BY rowid", (unit_id,)
    ).fetchall()
    return tuple(
        Figure(
            row["file_path"],
            row["page"],
            json.loads(row["region_json"] or "null"),
            row["caption"],
        )
        for row in rows
    )


def _node(
    conn: sqlite3.Connection,
    row: sqlite3.Row,
    by_parent: dict[str | None, list[sqlite3.Row]],
) -> Node:
    return Node(
        title=row["title"],
        structure_origin=StructureOrigin(row["structure_origin"]),
        locator_start=json.loads(row["locator_start_json"]),
        locator_end=json.loads(row["locator_end_json"]),
        children=tuple(
            _node(conn, child, by_parent) for child in by_parent.get(row["id"], [])
        ),
        passages=_passages(conn, row["id"]),
        figures=_figures(conn, row["id"]),
        unit_id=row["id"],
    )


def load_tree(conn: sqlite3.Connection, source_id: str) -> UnitTree:
    rows = conn.execute(
        "SELECT * FROM unit WHERE source_id = ? AND retired_at IS NULL ORDER BY ordinal",
        (source_id,),
    ).fetchall()
    by_parent: dict[str | None, list[sqlite3.Row]] = {}
    for row in rows:
        by_parent.setdefault(row["parent_id"], []).append(row)
    return UnitTree(
        roots=tuple(_node(conn, row, by_parent) for row in by_parent.get(None, []))
    )


def _figure_id(unit_id: str, index: int, figure: Figure) -> str:
    material = f"{unit_id}\n{index}\n{figure.file}"
    return (
        FIGURE_ID_PREFIX
        + hashlib.sha256(material.encode("utf-8")).hexdigest()[:FIGURE_ID_HEX]
    )


def _write_node(
    conn: sqlite3.Connection,
    source_id: str,
    node: Node,
    parent_id: str | None,
    ordinal: int,
) -> None:
    conn.execute(
        UNIT_UPSERT,
        (
            node.unit_id,
            source_id,
            parent_id,
            ordinal,
            node.title,
            node.structure_origin,
            json.dumps(node.locator_start, ensure_ascii=False),
            json.dumps(node.locator_end, ensure_ascii=False),
            node.words,
            node.seconds,
            int(node.is_leaf),
        ),
    )
    conn.executemany(
        "INSERT INTO passage (id, unit_id, ordinal, text, locator_json, ocr) VALUES (?, ?, ?, ?, ?, ?)",
        [
            (
                p.passage_id,
                node.unit_id,
                index,
                p.text,
                json.dumps(p.locator, ensure_ascii=False),
                int(p.ocr),
            )
            for index, p in enumerate(node.passages)
        ],
    )
    conn.executemany(
        "INSERT INTO figure (id, unit_id, file_path, page, region_json, caption) VALUES (?, ?, ?, ?, ?, ?)",
        [
            (
                _figure_id(str(node.unit_id), index, f),
                node.unit_id,
                f.file,
                f.page,
                json.dumps(f.region),
                f.caption,
            )
            for index, f in enumerate(node.figures)
        ],
    )
    for index, child in enumerate(node.children):
        _write_node(conn, source_id, child, node.unit_id, index)


def _unit_ids(nodes: tuple[Node, ...]) -> list[str]:
    return [unit_id for node in nodes for unit_id in (str(node.unit_id), *_unit_ids(node.children))]


def write_tree(conn: sqlite3.Connection, source_id: str, tree: UnitTree) -> None:
    conn.execute("DELETE FROM passage WHERE unit_id IN (SELECT id FROM unit WHERE source_id = ?)", (source_id,))
    conn.execute("DELETE FROM figure WHERE unit_id IN (SELECT id FROM unit WHERE source_id = ?)", (source_id,))
    conn.execute(
        "UPDATE unit SET retired_at = ? WHERE source_id = ? AND retired_at IS NULL"
        " AND id NOT IN (SELECT value FROM json_each(?))",
        (clock.now().isoformat(), source_id, json.dumps(_unit_ids(tree.roots))),
    )
    for index, root in enumerate(tree.roots):
        _write_node(conn, source_id, root, None, index)
