import json
import secrets
import sqlite3
from enum import StrEnum

from pydantic import BaseModel, Field

from organon import clock
from organon.corpus.citations import CitationIn, citation_error, verify
from organon.corpus.unit_store import live_unit
from organon.errors import CitationsRejected, ErrorCode, ErrorEntry, NotFound

CARD_ID_PREFIX = "c-"
IDEA_UNIT_ID_PREFIX = "iu-"
CITATION_ID_PREFIX = "ct-"
ID_BYTES = 5
AGENT_AUTHOR = "agent"
MAX_SUMMARY_CHARS = 4000

SCOPE_PASSAGES_SQL = """
WITH RECURSIVE scope (id) AS (
  SELECT value FROM json_each(?)
  UNION
  SELECT unit.id FROM unit JOIN scope ON unit.parent_id = scope.id WHERE unit.retired_at IS NULL
)
SELECT passage.id FROM passage JOIN scope ON passage.unit_id = scope.id
"""


class OwnerKind(StrEnum):
    CARD = "card"
    IDEA_UNIT = "idea_unit"
    ITEM = "item"


class KeyTerm(BaseModel):
    term: str = Field(min_length=1)
    definition: str | None = None


class IdeaUnitIn(BaseModel):
    text: str = Field(min_length=1)
    citations: list[CitationIn]


class CardIn(BaseModel):
    unit_id: str
    summary: str = Field(min_length=1, max_length=MAX_SUMMARY_CHARS)
    key_terms: list[KeyTerm]
    prerequisites: list[str]
    citations: list[CitationIn] = Field(min_length=1)
    idea_units: list[IdeaUnitIn] = []


class StoredCitation(BaseModel):
    citation_id: str
    passage_id: str
    match_position: int


class StoredIdeaUnit(BaseModel):
    idea_unit_id: str
    text: str


class PutCardOut(BaseModel):
    card_id: str
    citations: list[StoredCitation]
    idea_units: list[StoredIdeaUnit]


class CardCitation(StoredCitation):
    quote: str


class CardIdeaUnit(StoredIdeaUnit):
    citations: list[CardCitation]


class CardOut(BaseModel):
    card_id: str
    unit_id: str
    summary: str
    key_terms: list[KeyTerm]
    prerequisites: list[str]
    citations: list[CardCitation]
    idea_units: list[CardIdeaUnit]
    author: str
    written_at: str


def _new_id(prefix: str) -> str:
    return prefix + secrets.token_hex(ID_BYTES)


def _require_prerequisites(conn: sqlite3.Connection, prerequisites: list[str]) -> None:
    for index, unit_id in enumerate(prerequisites):
        try:
            live_unit(conn, unit_id)
        except NotFound as error:
            raise NotFound(error.code, error.message, f"prerequisites[{index}]") from error


def _outside_error(
    conn: sqlite3.Connection, citation: CitationIn, field: str, allowed: set[str]
) -> ErrorEntry | None:
    if citation.passage_id in allowed:
        return None
    if conn.execute("SELECT 1 FROM passage WHERE id = ?", (citation.passage_id,)).fetchone() is None:
        return None
    message = f"passage {citation.passage_id} is not in the unit or in a prerequisite unit"
    return ErrorEntry(f"{field}.passage_id", ErrorCode.CITATION_OUTSIDE_UNIT, message)


def _require_citations(conn: sqlite3.Connection, card: CardIn) -> None:
    scope = json.dumps([card.unit_id, *card.prerequisites])
    allowed = {row["id"] for row in conn.execute(SCOPE_PASSAGES_SQL, (scope,))}
    groups = [("citations", card.citations)]
    groups += [(f"idea_units[{index}].citations", idea.citations) for index, idea in enumerate(card.idea_units)]
    errors = [
        error
        for prefix, citations in groups
        for index, citation in enumerate(citations)
        if (
            error := _outside_error(conn, citation, f"{prefix}[{index}]", allowed)
            or citation_error(conn, citation, f"{prefix}[{index}]")
        )
    ]
    if errors:
        raise CitationsRejected(errors)


def store_citations(
    conn: sqlite3.Connection, owner_kind: OwnerKind, owner_id: str, citations: list[CitationIn]
) -> list[StoredCitation]:
    stored: list[StoredCitation] = []
    for citation in citations:
        position = verify(conn, citation.passage_id, citation.quote).position
        row = StoredCitation(
            citation_id=_new_id(CITATION_ID_PREFIX), passage_id=citation.passage_id, match_position=position
        )
        conn.execute(
            "INSERT INTO citation (id, owner_kind, owner_id, passage_id, quote, match_position)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (row.citation_id, owner_kind, owner_id, row.passage_id, citation.quote, row.match_position),
        )
        stored.append(row)
    return stored


def put_unit_card(conn: sqlite3.Connection, card: CardIn) -> PutCardOut:
    live_unit(conn, card.unit_id)
    _require_prerequisites(conn, card.prerequisites)
    _require_citations(conn, card)
    card_id = _new_id(CARD_ID_PREFIX)
    ideas = [(_new_id(IDEA_UNIT_ID_PREFIX), idea) for idea in card.idea_units]
    conn.execute(
        "INSERT INTO unit_card (id, unit_id, summary, key_terms_json, prerequisites_json, idea_units_json,"
        " author, written_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            card_id,
            card.unit_id,
            card.summary,
            json.dumps([term.model_dump() for term in card.key_terms], ensure_ascii=False),
            json.dumps(card.prerequisites),
            json.dumps(
                [{"idea_unit_id": idea_id, **idea.model_dump()} for idea_id, idea in ideas], ensure_ascii=False
            ),
            AGENT_AUTHOR,
            clock.now().isoformat(),
        ),
    )
    citations = store_citations(conn, OwnerKind.CARD, card_id, card.citations)
    for idea_id, idea in ideas:
        store_citations(conn, OwnerKind.IDEA_UNIT, idea_id, idea.citations)
    conn.commit()
    return PutCardOut(
        card_id=card_id,
        citations=citations,
        idea_units=[StoredIdeaUnit(idea_unit_id=idea_id, text=idea.text) for idea_id, idea in ideas],
    )


def citations_of(conn: sqlite3.Connection, owner_kind: OwnerKind, owner_id: str) -> list[CardCitation]:
    rows = conn.execute(
        "SELECT * FROM citation WHERE owner_kind = ? AND owner_id = ? ORDER BY rowid", (owner_kind, owner_id)
    ).fetchall()
    return [
        CardCitation(
            citation_id=row["id"],
            passage_id=row["passage_id"],
            quote=row["quote"],
            match_position=row["match_position"],
        )
        for row in rows
    ]


def get_unit_card(conn: sqlite3.Connection, unit_id: str) -> CardOut:
    live_unit(conn, unit_id)
    row = conn.execute("SELECT * FROM unit_card WHERE unit_id = ? ORDER BY rowid DESC LIMIT 1", (unit_id,)).fetchone()
    if row is None:
        raise NotFound(ErrorCode.UNKNOWN_CARD, f"unit {unit_id} has no card", "unit_id")
    return CardOut(
        card_id=row["id"],
        unit_id=unit_id,
        summary=row["summary"],
        key_terms=json.loads(row["key_terms_json"]),
        prerequisites=json.loads(row["prerequisites_json"]),
        citations=citations_of(conn, OwnerKind.CARD, row["id"]),
        idea_units=[
            CardIdeaUnit(
                idea_unit_id=idea["idea_unit_id"],
                text=idea["text"],
                citations=citations_of(conn, OwnerKind.IDEA_UNIT, idea["idea_unit_id"]),
            )
            for idea in json.loads(row["idea_units_json"])
        ],
        author=row["author"],
        written_at=row["written_at"],
    )
