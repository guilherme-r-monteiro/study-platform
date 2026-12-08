import json
import sqlite3
import unicodedata
from difflib import SequenceMatcher

from pydantic import BaseModel, Field

from organon.corpus.structure import Node, UnitTree
from organon.errors import ErrorCode, ErrorEntry, NotFound, OrganonError

MIN_QUOTE_CHARS = 8
MAX_QUOTE_CHARS = 2000
SIMILARITY_DIGITS = 3
SPACE = " "
REMOVED_CITED_SQL = """
SELECT DISTINCT citation.passage_id FROM citation
JOIN passage ON passage.id = citation.passage_id
JOIN unit ON unit.id = passage.unit_id
WHERE unit.source_id = ? AND citation.passage_id NOT IN (SELECT value FROM json_each(?))
ORDER BY citation.passage_id
"""


class CitationIn(BaseModel):
    passage_id: str
    quote: str = Field(min_length=1, max_length=MAX_QUOTE_CHARS)


class CitationCheck(BaseModel):
    match: bool
    position: int | None
    similarity: float
    best_match_text: str


def _fold(char: str) -> str:
    folded = unicodedata.normalize("NFKD", unicodedata.normalize("NFKD", char).casefold())
    return "".join(part for part in folded if not unicodedata.combining(part))


def normalize(text: str) -> tuple[str, list[int]]:
    chars: list[str] = []
    offsets: list[int] = []
    for offset, char in enumerate(text):
        for part in _fold(char):
            folded = SPACE if part.isspace() else part
            if folded == SPACE and (not chars or chars[-1] == SPACE):
                continue
            chars.append(folded)
            offsets.append(offset)
    if chars and chars[-1] == SPACE:
        chars.pop()
        offsets.pop()
    return "".join(chars), offsets


def _original_slice(text: str, offsets: list[int], start: int, length: int) -> str:
    window = offsets[start : start + length]
    end = window[-1] + 1
    while end < len(text) and unicodedata.combining(text[end]):
        end += 1
    return text[window[0] : end]


def _best_window(passage: str, quote: str) -> tuple[int, float]:
    matcher = SequenceMatcher(autojunk=False)
    matcher.set_seq2(quote)
    best_start, best_ratio = 0, 0.0
    for start in range(max(len(passage) - len(quote), 0) + 1):
        matcher.set_seq1(passage[start : start + len(quote)])
        if matcher.quick_ratio() <= best_ratio:
            continue
        ratio = matcher.ratio()
        if ratio > best_ratio:
            best_start, best_ratio = start, ratio
    return best_start, best_ratio


def _no_position() -> CitationCheck:
    return CitationCheck(match=False, position=None, similarity=0, best_match_text="")


def check_quote(passage_text: str, quote: str) -> CitationCheck:
    passage, offsets = normalize(passage_text)
    wanted, _ = normalize(quote)
    if len(wanted) < MIN_QUOTE_CHARS or not passage:
        return _no_position()
    found = passage.find(wanted)
    start, ratio = (found, 1.0) if found >= 0 else _best_window(passage, wanted)
    return CitationCheck(
        match=found >= 0,
        position=offsets[start],
        similarity=round(ratio, SIMILARITY_DIGITS),
        best_match_text=_original_slice(passage_text, offsets, start, len(wanted)),
    )


def verify(conn: sqlite3.Connection, passage_id: str, quote: str) -> CitationCheck:
    row = conn.execute("SELECT text FROM passage WHERE id = ?", (passage_id,)).fetchone()
    if row is None:
        raise NotFound(ErrorCode.UNKNOWN_PASSAGE, f"no passage {passage_id}", "passage_id")
    return check_quote(row["text"], quote)


def citation_error(conn: sqlite3.Connection, citation: CitationIn, field: str) -> ErrorEntry | None:
    try:
        check = verify(conn, citation.passage_id, citation.quote)
    except NotFound as error:
        return ErrorEntry(f"{field}.passage_id", error.code, error.message)
    if check.match:
        return None
    message = f'best position {check.position}, similarity {check.similarity}: "{check.best_match_text}"'
    return ErrorEntry(f"{field}.quote", ErrorCode.CITATION_MISMATCH, message)


def verify_citations(conn: sqlite3.Connection, citations: list[CitationIn], field_prefix: str) -> list[ErrorEntry]:
    errors = (citation_error(conn, citation, f"{field_prefix}[{index}]") for index, citation in enumerate(citations))
    return [error for error in errors if error is not None]


def _passage_ids(nodes: tuple[Node, ...]) -> list[str]:
    return [
        passage_id
        for node in nodes
        for passage_id in (*(str(p.passage_id) for p in node.passages), *_passage_ids(node.children))
    ]


def require_cited_passages_kept(conn: sqlite3.Connection, source_id: str, tree: UnitTree) -> None:
    kept = json.dumps(_passage_ids(tree.roots))
    removed = [row["passage_id"] for row in conn.execute(REMOVED_CITED_SQL, (source_id, kept))]
    if removed:
        message = f"the new ingest removes cited passages: {', '.join(removed)}"
        raise OrganonError(ErrorCode.INGEST_FAILED, message)
