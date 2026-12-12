import json
import secrets
import sqlite3
from enum import StrEnum
from pathlib import Path
from typing import Self

from pydantic import BaseModel, Field, JsonValue, model_validator

from organon import clock
from organon.corpus import reader
from organon.corpus.cards import OwnerKind, citations_of, store_citations
from organon.corpus.citations import CitationIn
from organon.corpus.unit_store import live_unit
from organon.engine.prebuild import queue_prebuild
from organon.errors import STATUS_INVALID, ErrorCode, ErrorEntry, Invalid, NotFound
from organon.items.validate import MAX_CITATIONS, FieldError, ItemIn, check_item, enabled_types, validate_items

ITEM_ID_PREFIX = "i-"
NARRATION_ID_PREFIX = "n-"
ID_BYTES = 6
DEFAULT_LIMIT = 50
MAX_LIMIT = 500
MAX_NARRATION_CHARS = 20_000
MAX_REASON = 500
SQLITE_MAX_INTEGER = 2**63 - 1


class ItemOrigin(StrEnum):
    AGENT = "agent"
    LEARNER = "learner"
    IMPORTED = "imported"


class ItemStatus(StrEnum):
    ACTIVE = "active"
    RETIRED = "retired"


class ItemChange(BaseModel):
    body: dict[str, JsonValue] | None = None
    answer: dict[str, JsonValue] | None = None
    rubric: dict[str, JsonValue] | None = None
    media: list[JsonValue] | None = None
    citations: list[CitationIn] | None = Field(default=None, min_length=1, max_length=MAX_CITATIONS)
    reason: str = Field(min_length=1, max_length=MAX_REASON)


class ItemFilter(BaseModel):
    path_id: str
    status: ItemStatus | None = None
    unit_id: str | None = None
    limit: int = Field(default=DEFAULT_LIMIT, ge=1, le=MAX_LIMIT)
    cursor: str | None = None


class Narration(BaseModel):
    item_id: str | None = None
    unit_id: str | None = None
    text: str = Field(min_length=1, max_length=MAX_NARRATION_CHARS)

    @model_validator(mode="after")
    def one_owner(self) -> Self:
        if (self.item_id is None) == (self.unit_id is None):
            raise ValueError("give exactly one of item_id and unit_id")
        return self


class ItemSummary(BaseModel):
    item_id: str
    type: str
    unit_id: str
    status: ItemStatus
    version: int
    origin: ItemOrigin
    created_at: str


class ItemList(BaseModel):
    items: list[ItemSummary]
    next_cursor: str | None


class ItemCitation(BaseModel):
    passage_id: str
    quote: str
    match_position: int


class ItemDetail(BaseModel):
    item_id: str
    path_id: str
    type: str
    unit_id: str
    status: ItemStatus
    version: int
    origin: ItemOrigin
    body: dict[str, JsonValue]
    answer: dict[str, JsonValue]
    rubric: dict[str, JsonValue] | None
    media: list[JsonValue]
    template: dict[str, JsonValue] | None
    citations: list[ItemCitation]


class ItemSource(BaseModel):
    item_id: str
    unit: reader.UnitOut
    citations: list[ItemCitation]


class AddedItems(BaseModel):
    item_ids: list[str]


class UpdatedItem(BaseModel):
    item_id: str
    version: int


class RetiredItem(BaseModel):
    item_id: str
    status: ItemStatus


class StoredNarration(BaseModel):
    narration_id: str
    job_id: str | None


class ItemsRejected(Invalid):
    def __init__(self, failed: list[FieldError]) -> None:
        super().__init__(ErrorCode.SCHEMA_VIOLATION, "the items did not pass their checks")
        statuses = {error.status for error in failed}
        self.status = statuses.pop() if len(statuses) == 1 else STATUS_INVALID
        self._failed = failed

    def entries(self) -> list[ErrorEntry]:
        return [ErrorEntry(error.field, error.code, error.message) for error in self._failed]


def _json(value: JsonValue) -> str:
    return json.dumps(value, ensure_ascii=False)


def _optional_json(value: JsonValue) -> str | None:
    return None if value is None else _json(value)


def _type_name(row: sqlite3.Row) -> str:
    return f"{row['type_id']}@{row['type_major']}"


def _require_item(conn: sqlite3.Connection, item_id: str) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM item WHERE id = ?", (item_id,)).fetchone()
    if row is None:
        raise NotFound(ErrorCode.UNKNOWN_ITEM, f"no item {item_id}", "item_id")
    return row


def _citations(conn: sqlite3.Connection, item_id: str) -> list[ItemCitation]:
    return [
        ItemCitation(passage_id=found.passage_id, quote=found.quote, match_position=found.match_position)
        for found in citations_of(conn, OwnerKind.ITEM, item_id)
    ]


def _insert_item(conn: sqlite3.Connection, path_id: str, item: ItemIn) -> str:
    item_id = ITEM_ID_PREFIX + secrets.token_hex(ID_BYTES)
    type_id, _, major = item.type.partition("@")
    conn.execute(
        "INSERT INTO item (id, path_id, unit_id, type_id, type_major, body_json, answer_json, rubric_json,"
        " media_json, template_json, origin, version, status, created_at)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)",
        (
            item_id,
            path_id,
            item.unit_id,
            type_id,
            int(major),
            _json(item.body),
            _json(item.answer),
            _optional_json(item.rubric),
            _json(item.media),
            _optional_json(None if item.template is None else item.template.model_dump()),
            ItemOrigin.AGENT,
            ItemStatus.ACTIVE,
            clock.now().isoformat(),
        ),
    )
    store_citations(conn, OwnerKind.ITEM, item_id, item.citations)
    return item_id


def add_items(
    conn: sqlite3.Connection, path_id: str, items: list[ItemIn], home: Path | None = None, files_root: Path | None = None
) -> AddedItems:
    conn.execute("BEGIN IMMEDIATE")
    if failed := validate_items(conn, path_id, items, home, files_root):
        raise ItemsRejected(failed)
    added = AddedItems(item_ids=[_insert_item(conn, path_id, item) for item in items])
    queue_prebuild(conn, path_id)
    return added


def _after(cursor: str | None) -> int:
    if cursor is None:
        return 0
    digits = cursor.isascii() and cursor.isdigit() and len(cursor) <= len(str(SQLITE_MAX_INTEGER))
    if not digits or int(cursor) > SQLITE_MAX_INTEGER:
        raise Invalid(ErrorCode.INVALID_CURSOR, "cursor is not a value from a previous answer", "cursor")
    return int(cursor)


after_position = _after


def require_path(conn: sqlite3.Connection, path_id: str) -> None:
    if conn.execute("SELECT 1 FROM path WHERE id = ?", (path_id,)).fetchone() is None:
        raise NotFound(ErrorCode.UNKNOWN_PATH, f"no path {path_id}", "path_id")


def list_items(conn: sqlite3.Connection, wanted: ItemFilter) -> ItemList:
    require_path(conn, wanted.path_id)
    rows = conn.execute(
        "SELECT rowid AS position, * FROM item WHERE path_id = :path_id AND rowid > :after"
        " AND (:status IS NULL OR status = :status) AND (:unit_id IS NULL OR unit_id = :unit_id)"
        " ORDER BY rowid LIMIT :limit",
        {
            "path_id": wanted.path_id,
            "after": _after(wanted.cursor),
            "status": wanted.status,
            "unit_id": wanted.unit_id,
            "limit": wanted.limit + 1,
        },
    ).fetchall()
    page = rows[: wanted.limit]
    return ItemList(
        items=[
            ItemSummary(
                item_id=row["id"],
                type=_type_name(row),
                unit_id=row["unit_id"],
                status=row["status"],
                version=row["version"],
                origin=row["origin"],
                created_at=row["created_at"],
            )
            for row in page
        ],
        next_cursor=str(page[-1]["position"]) if len(rows) > wanted.limit else None,
    )


def get_item(conn: sqlite3.Connection, item_id: str) -> ItemDetail:
    row = _require_item(conn, item_id)
    return ItemDetail(
        item_id=item_id,
        path_id=row["path_id"],
        type=_type_name(row),
        unit_id=row["unit_id"],
        status=row["status"],
        version=row["version"],
        origin=row["origin"],
        body=json.loads(row["body_json"]),
        answer=json.loads(row["answer_json"]),
        rubric=json.loads(row["rubric_json"] or "null"),
        media=json.loads(row["media_json"]),
        template=json.loads(row["template_json"] or "null"),
        citations=_citations(conn, item_id),
    )


def _changed_item(current: ItemDetail, change: ItemChange) -> ItemIn:
    given = change.model_dump(include=set(ItemIn.model_fields), exclude_unset=True)
    replaced = {name: value for name, value in given.items() if value is not None or name == "rubric"}
    return ItemIn.model_validate(current.model_dump(include=set(ItemIn.model_fields)) | replaced)


def _keep_version(conn: sqlite3.Connection, current: ItemDetail, reason: str) -> None:
    conn.execute(
        "INSERT INTO item_version (item_id, version, body_json, answer_json, rubric_json, media_json,"
        " citations_json, reason, replaced_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            current.item_id,
            current.version,
            _json(current.body),
            _json(current.answer),
            _optional_json(current.rubric),
            _json(current.media),
            _json([citation.model_dump() for citation in current.citations]),
            reason,
            clock.now().isoformat(),
        ),
    )


def update_item(
    conn: sqlite3.Connection, item_id: str, change: ItemChange, home: Path | None = None, files_root: Path | None = None
) -> UpdatedItem:
    conn.execute("BEGIN IMMEDIATE")
    current = get_item(conn, item_id)
    item = _changed_item(current, change)
    types = enabled_types(conn, current.path_id, home)
    if failed := check_item(conn, current.path_id, item, types, "", files_root):
        raise ItemsRejected(failed)
    _keep_version(conn, current, change.reason)
    version = current.version + 1
    conn.execute(
        "UPDATE item SET body_json = ?, answer_json = ?, rubric_json = ?, media_json = ?, version = ? WHERE id = ?",
        (_json(item.body), _json(item.answer), _optional_json(item.rubric), _json(item.media), version, item_id),
    )
    conn.execute("DELETE FROM citation WHERE owner_kind = ? AND owner_id = ?", (OwnerKind.ITEM, item_id))
    store_citations(conn, OwnerKind.ITEM, item_id, item.citations)
    queue_prebuild(conn, current.path_id)
    return UpdatedItem(item_id=item_id, version=version)


def retire_item(conn: sqlite3.Connection, item_id: str, reason: str) -> RetiredItem:
    row = _require_item(conn, item_id)
    conn.execute(
        "UPDATE item SET status = ?, retired_reason = ? WHERE id = ?", (ItemStatus.RETIRED, reason, item_id)
    )
    queue_prebuild(conn, row["path_id"])
    return RetiredItem(item_id=item_id, status=ItemStatus.RETIRED)


def put_narration(conn: sqlite3.Connection, narration: Narration) -> StoredNarration:
    if narration.item_id is not None:
        _require_item(conn, narration.item_id)
    else:
        live_unit(conn, narration.unit_id)
    row = conn.execute(
        "INSERT INTO narration (id, item_id, unit_id, text) VALUES (?, ?, ?, ?)"
        " ON CONFLICT (item_id) DO UPDATE SET text = excluded.text, speech_key = NULL"
        " ON CONFLICT (unit_id) DO UPDATE SET text = excluded.text, speech_key = NULL RETURNING id",
        (NARRATION_ID_PREFIX + secrets.token_hex(ID_BYTES), narration.item_id, narration.unit_id, narration.text),
    ).fetchone()
    return StoredNarration(narration_id=row["id"], job_id=None)


def item_source(conn: sqlite3.Connection, subject_id: str, item_id: str) -> ItemSource:
    row = _require_item(conn, item_id)
    return ItemSource(
        item_id=item_id,
        unit=reader.get_unit(conn, subject_id, row["unit_id"], reader.UnitFormat.TEXT),
        citations=_citations(conn, item_id),
    )
