import json
import sqlite3
from enum import StrEnum

from pydantic import BaseModel, JsonValue

from organon.corpus.outline import units_by_parent
from organon.corpus.unit_store import live_unit, require_source
from organon.errors import ErrorCode, NotFound

PASSAGE_SEPARATOR = "\n\n"
MEDIA_ROUTE = "/media/{subject_id}/{file_path}"


class UnitFormat(StrEnum):
    TEXT = "text"
    PASSAGES = "passages"


class SourceRef(BaseModel):
    source_id: str
    title: str
    type: str
    origin_url: str | None
    origin_path: str | None
    entered_at: str
    sha256: str | None


class PassageOut(BaseModel):
    passage_id: str
    ordinal: int
    text: str
    locator: dict[str, JsonValue]
    ocr: bool


class FigureOut(BaseModel):
    figure_id: str
    url: str
    page: int | None
    region: list[float] | None
    caption: str | None


class UnitOut(BaseModel):
    unit_id: str
    title: str
    path: list[str]
    source: SourceRef
    text: str
    passages: list[PassageOut]
    figures: list[FigureOut]


class PassageDetail(BaseModel):
    passage_id: str
    unit_id: str
    ordinal: int
    text: str
    locator: dict[str, JsonValue]
    ocr: bool
    unit_path: list[str]
    source: SourceRef


class ContextPassage(BaseModel):
    passage_id: str
    unit_id: str
    ordinal: int
    text: str
    locator: dict[str, JsonValue]


class ContextOut(BaseModel):
    center_passage_id: str
    passages: list[ContextPassage]


def source_ref(row: sqlite3.Row) -> SourceRef:
    return SourceRef(
        source_id=row["id"],
        title=row["title"],
        type=row["type"],
        origin_url=row["origin_url"],
        origin_path=row["origin_path"],
        entered_at=row["entered_at"],
        sha256=row["sha256"],
    )


def unit_path(conn: sqlite3.Connection, unit: sqlite3.Row) -> list[str]:
    titles = [unit["title"]]
    parent_id = unit["parent_id"]
    while parent_id is not None:
        parent = conn.execute(
            "SELECT title, parent_id FROM unit WHERE id = ?", (parent_id,)
        ).fetchone()
        titles.insert(0, parent["title"])
        parent_id = parent["parent_id"]
    return titles


def _leaves(
    grouped: dict[str | None, list[sqlite3.Row]], rows: list[sqlite3.Row]
) -> list[str]:
    return [
        leaf
        for row in rows
        for leaf in (
            [row["id"]]
            if row["is_leaf"]
            else _leaves(grouped, grouped.get(row["id"], []))
        )
    ]


def _passage_rows(conn: sqlite3.Connection, leaf_ids: list[str]) -> list[sqlite3.Row]:
    return [
        row
        for leaf_id in leaf_ids
        for row in conn.execute(
            "SELECT * FROM passage WHERE unit_id = ? ORDER BY ordinal", (leaf_id,)
        ).fetchall()
    ]


def _figures(
    conn: sqlite3.Connection, subject_id: str, leaf_ids: list[str]
) -> list[FigureOut]:
    return [
        FigureOut(
            figure_id=row["id"],
            url=MEDIA_ROUTE.format(subject_id=subject_id, file_path=row["file_path"]),
            page=row["page"],
            region=json.loads(row["region_json"] or "null"),
            caption=row["caption"],
        )
        for leaf_id in leaf_ids
        for row in conn.execute(
            "SELECT * FROM figure WHERE unit_id = ? ORDER BY rowid", (leaf_id,)
        ).fetchall()
    ]


def _passage_out(row: sqlite3.Row) -> PassageOut:
    return PassageOut(
        passage_id=row["id"],
        ordinal=row["ordinal"],
        text=row["text"],
        locator=json.loads(row["locator_json"]),
        ocr=bool(row["ocr"]),
    )


def get_unit(
    conn: sqlite3.Connection, subject_id: str, unit_id: str, unit_format: UnitFormat
) -> UnitOut:
    unit = live_unit(conn, unit_id)
    leaf_ids = _leaves(units_by_parent(conn, unit["source_id"]), [unit])
    passages = [_passage_out(row) for row in _passage_rows(conn, leaf_ids)]
    return UnitOut(
        unit_id=unit_id,
        title=unit["title"],
        path=unit_path(conn, unit),
        source=source_ref(require_source(conn, unit["source_id"])),
        text=PASSAGE_SEPARATOR.join(passage.text for passage in passages),
        passages=passages if unit_format == UnitFormat.PASSAGES else [],
        figures=_figures(conn, subject_id, leaf_ids),
    )


def _passage_row(conn: sqlite3.Connection, passage_id: str) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM passage WHERE id = ?", (passage_id,)).fetchone()
    if row is None:
        raise NotFound(
            ErrorCode.UNKNOWN_PASSAGE, f"no passage {passage_id}", "passage_id"
        )
    return row


def get_passage(conn: sqlite3.Connection, passage_id: str) -> PassageDetail:
    row = _passage_row(conn, passage_id)
    unit = live_unit(conn, row["unit_id"])
    return PassageDetail(
        passage_id=row["id"],
        unit_id=row["unit_id"],
        ordinal=row["ordinal"],
        text=row["text"],
        locator=json.loads(row["locator_json"]),
        ocr=bool(row["ocr"]),
        unit_path=unit_path(conn, unit),
        source=source_ref(require_source(conn, unit["source_id"])),
    )


def get_context(
    conn: sqlite3.Connection, passage_id: str, before: int, after: int
) -> ContextOut:
    center = _passage_row(conn, passage_id)
    unit = live_unit(conn, center["unit_id"])
    grouped = units_by_parent(conn, unit["source_id"])
    rows = _passage_rows(conn, _leaves(grouped, grouped.get(None, [])))
    index = [row["id"] for row in rows].index(passage_id)
    window = rows[max(index - before, 0) : index + after + 1]
    return ContextOut(
        center_passage_id=passage_id,
        passages=[
            ContextPassage(
                passage_id=row["id"],
                unit_id=row["unit_id"],
                ordinal=row["ordinal"],
                text=row["text"],
                locator=json.loads(row["locator_json"]),
            )
            for row in window
        ],
    )
