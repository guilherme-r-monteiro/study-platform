import json
import re
import sqlite3
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Literal

import numpy as np
from pydantic import BaseModel, JsonValue

from organon.corpus import embedding
from organon.corpus.index import blob_vector
from organon.corpus.reader import unit_path
from organon.corpus.synonyms import SynonymPair, expand
from organon.corpus.tokens import count_tokens, cut_to_tokens
from organon.corpus.unit_store import live_unit
from organon.errors import ErrorCode, OrganonError

FUSION_K = 60
CANDIDATES = 50
RERANK_CANDIDATES = 10
RELATED_TOP_PAIRS = 3
PASSAGE_JOIN = "\n\n"
QUERY_TERM = re.compile(r"\w+")
RELATED_ORIGIN = "guess"

SCOPE_CTE = """
WITH RECURSIVE scoped(id) AS (
  SELECT value FROM json_each(:unit_ids)
  UNION SELECT u.id FROM unit u JOIN scoped s ON u.parent_id = s.id
)
"""

SCOPE_WHERE = """
u.retired_at IS NULL
AND (:source_ids IS NULL OR u.source_id IN (SELECT value FROM json_each(:source_ids)))
AND (:unit_ids IS NULL OR u.id IN (SELECT id FROM scoped))
"""

LEXICAL_SQL = f"""{SCOPE_CTE}
SELECT passage_fts.passage_id AS passage_id, bm25(passage_fts) AS rank
FROM passage_fts JOIN passage p ON p.id = passage_fts.passage_id JOIN unit u ON u.id = p.unit_id
WHERE passage_fts MATCH :match AND {SCOPE_WHERE}
ORDER BY rank LIMIT :limit
"""

VECTORS_SQL = f"""{SCOPE_CTE}
SELECT v.passage_id AS passage_id, v.vector AS vector
FROM passage_vector v JOIN passage p ON p.id = v.passage_id JOIN unit u ON u.id = p.unit_id
WHERE v.model = :model AND v.model_version = :version AND {SCOPE_WHERE}
"""

PASSAGE_SQL = """
SELECT p.id, p.text, p.locator_json, p.unit_id, u.source_id, s.title AS source_title
FROM passage p JOIN unit u ON u.id = p.unit_id JOIN source s ON s.id = u.source_id
WHERE p.id = ?
"""

UNIT_VECTORS_SQL = """
SELECT p.unit_id AS unit_id, v.vector AS vector
FROM passage_vector v JOIN passage p ON p.id = v.passage_id JOIN unit u ON u.id = p.unit_id
WHERE v.model = ? AND v.model_version = ? AND u.retired_at IS NULL AND u.is_leaf = 1 AND u.source_id != ?
ORDER BY u.rowid, p.ordinal
"""

Ranking = list[tuple[str, float]]


class SearchMode(StrEnum):
    LEXICAL = "lexical"
    SEMANTIC = "semantic"
    HYBRID = "hybrid"


class SearchWarning(StrEnum):
    LEXICAL_ONLY = "lexical_only"
    NO_VECTORS = "no_vectors"


class Scope(BaseModel):
    source_ids: list[str] | None = None
    unit_ids: list[str] | None = None


class ScoreSet(BaseModel):
    lexical: float | None
    semantic: float | None
    fused: float


class SearchPassage(BaseModel):
    passage_id: str
    text: str
    locator: dict[str, JsonValue]


class SourceBrief(BaseModel):
    source_id: str
    title: str


class SearchResult(BaseModel):
    unit_id: str
    unit_title: str
    unit_path: list[str]
    source: SourceBrief
    score: float
    scores: ScoreSet
    passages: list[SearchPassage]
    text: str
    truncated: bool


class ModelRef(BaseModel):
    name: str
    version: str


class SearchOut(BaseModel):
    results: list[SearchResult]
    model: ModelRef
    warnings: list[SearchWarning] = []


class RelatedUnit(BaseModel):
    unit_id: str
    title: str
    unit_path: list[str]
    source_id: str
    score: float
    origin: Literal["guess"] = RELATED_ORIGIN


@dataclass(frozen=True)
class SearchRequest:
    query: str
    mode: SearchMode
    k: int
    rerank: bool
    max_tokens: int
    scope: Scope = field(default_factory=Scope)
    synonyms: list[SynonymPair] = field(default_factory=list)


@dataclass(frozen=True)
class PassageScore:
    passage_id: str
    final: float
    scores: ScoreSet


def rrf(rankings: list[list[str]], k: int = FUSION_K) -> list[tuple[str, float]]:
    scores: dict[str, float] = {}
    for ranking in rankings:
        for rank, key in enumerate(ranking, start=1):
            scores[key] = scores.get(key, 0.0) + 1.0 / (k + rank)
    return sorted(scores.items(), key=lambda pair: -pair[1])


def _scope_params(scope: Scope) -> dict[str, str | None]:
    return {
        "source_ids": None if scope.source_ids is None else json.dumps(scope.source_ids),
        "unit_ids": None if scope.unit_ids is None else json.dumps(scope.unit_ids),
    }


def fts_match(query: str) -> str | None:
    terms = QUERY_TERM.findall(query)
    return " OR ".join(f'"{term}"' for term in terms) if terms else None


def lexical_ranking(conn: sqlite3.Connection, query: str, scope: Scope) -> Ranking:
    match = fts_match(query)
    if match is None:
        return []
    rows = conn.execute(LEXICAL_SQL, {**_scope_params(scope), "match": match, "limit": CANDIDATES}).fetchall()
    return [(row["passage_id"], -float(row["rank"])) for row in rows]


def semantic_ranking(conn: sqlite3.Connection, query: str, scope: Scope) -> Ranking:
    query_vector = embedding.embed([query], "query")[0]
    rows = conn.execute(VECTORS_SQL, {**_scope_params(scope), "model": embedding.EMBEDDING_MODEL, "version": embedding.EMBEDDING_MODEL_VERSION}).fetchall()
    if not rows:
        return []
    matrix = np.vstack([blob_vector(row["vector"]) for row in rows])
    similarities = matrix @ query_vector
    order = np.argsort(-similarities)[:CANDIDATES]
    return [(rows[int(index)]["passage_id"], float(similarities[int(index)])) for index in order]


def _best(rankings: list[Ranking]) -> dict[str, float]:
    best: dict[str, float] = {}
    for ranking in rankings:
        for key, score in ranking:
            best[key] = max(score, best.get(key, score))
    return best


def _lexical_rankings(conn: sqlite3.Connection, request: SearchRequest) -> list[Ranking]:
    queries = [request.query, *expand(request.query, request.synonyms)]
    return [lexical_ranking(conn, query, request.scope) for query in queries]


def _semantic_rankings(conn: sqlite3.Connection, request: SearchRequest) -> tuple[list[Ranking], list[SearchWarning]]:
    if request.mode == SearchMode.LEXICAL:
        return [], []
    try:
        return [semantic_ranking(conn, request.query, request.scope)], []
    except OrganonError as error:
        if request.mode == SearchMode.SEMANTIC or error.code != ErrorCode.MODEL_NOT_INSTALLED:
            raise
        return [], [SearchWarning.LEXICAL_ONLY]


def fused_passages(conn: sqlite3.Connection, request: SearchRequest, semantic: list[Ranking]) -> list[PassageScore]:
    lexical = [] if request.mode == SearchMode.SEMANTIC else _lexical_rankings(conn, request)
    lexical_best, semantic_best = _best(lexical), _best(semantic)
    fused = rrf([[key for key, _ in ranking] for ranking in [*lexical, *semantic]])
    return [
        PassageScore(key, score, ScoreSet(lexical=lexical_best.get(key), semantic=semantic_best.get(key), fused=score))
        for key, score in fused
    ]


def _passage_row(conn: sqlite3.Connection, passage_id: str) -> sqlite3.Row:
    return conn.execute(PASSAGE_SQL, (passage_id,)).fetchone()


def reranked(conn: sqlite3.Connection, query: str, passages: list[PassageScore]) -> list[PassageScore]:
    candidates = passages[:RERANK_CANDIDATES]
    texts = [_passage_row(conn, item.passage_id)["text"] for item in candidates]
    scores = embedding.rerank(query, texts)
    rescored = [PassageScore(item.passage_id, score, item.scores) for item, score in zip(candidates, scores, strict=True)]
    return [*sorted(rescored, key=lambda item: -item.final), *passages[RERANK_CANDIDATES:]]


def _cut_passages(rows: list[sqlite3.Row], max_tokens: int) -> tuple[list[SearchPassage], bool]:
    kept: list[SearchPassage] = []
    budget = max_tokens
    truncated = False
    for row in rows:
        if budget <= 0:
            return kept, True
        text, cut = cut_to_tokens(row["text"], budget)
        kept.append(SearchPassage(passage_id=row["id"], text=text, locator=json.loads(row["locator_json"])))
        budget -= count_tokens(text)
        truncated = truncated or cut
    return kept, truncated


def _result(conn: sqlite3.Connection, unit_id: str, items: list[PassageScore], max_tokens: int) -> SearchResult:
    unit = conn.execute("SELECT * FROM unit WHERE id = ?", (unit_id,)).fetchone()
    rows = [_passage_row(conn, item.passage_id) for item in items]
    passages, truncated = _cut_passages(rows, max_tokens)
    return SearchResult(
        unit_id=unit_id,
        unit_title=unit["title"],
        unit_path=unit_path(conn, unit),
        source=SourceBrief(source_id=rows[0]["source_id"], title=rows[0]["source_title"]),
        score=items[0].final,
        scores=items[0].scores,
        passages=passages,
        text=PASSAGE_JOIN.join(passage.text for passage in passages),
        truncated=truncated,
    )


def _grouped(conn: sqlite3.Connection, passages: list[PassageScore]) -> dict[str, list[PassageScore]]:
    groups: dict[str, list[PassageScore]] = {}
    for item in passages:
        unit_id = _passage_row(conn, item.passage_id)["unit_id"]
        groups.setdefault(unit_id, []).append(item)
    return groups


def search(conn: sqlite3.Connection, request: SearchRequest) -> SearchOut:
    semantic, warnings = _semantic_rankings(conn, request)
    passages = fused_passages(conn, request, semantic)
    if request.rerank:
        passages = reranked(conn, request.query, passages)
    groups = list(_grouped(conn, passages).items())[: request.k]
    return SearchOut(
        results=[_result(conn, unit_id, items, request.max_tokens) for unit_id, items in groups],
        model=ModelRef(name=embedding.EMBEDDING_MODEL, version=embedding.EMBEDDING_MODEL_VERSION),
        warnings=warnings,
    )


def _unit_matrix(conn: sqlite3.Connection, unit_id: str) -> np.ndarray | None:
    rows = conn.execute(
        "SELECT v.vector FROM passage_vector v JOIN passage p ON p.id = v.passage_id"
        " WHERE p.unit_id = ? AND v.model = ? AND v.model_version = ? ORDER BY p.ordinal",
        (unit_id, embedding.EMBEDDING_MODEL, embedding.EMBEDDING_MODEL_VERSION),
    ).fetchall()
    return np.vstack([blob_vector(row["vector"]) for row in rows]) if rows else None


def _top_pairs_mean(similarities: np.ndarray) -> float:
    flat = np.sort(similarities.ravel())[::-1][:RELATED_TOP_PAIRS]
    return float(flat.mean())


def unit_has_vectors(conn: sqlite3.Connection, unit_id: str) -> bool:
    return _unit_matrix(conn, unit_id) is not None


def related_units(conn: sqlite3.Connection, unit_id: str, k: int) -> list[RelatedUnit]:
    unit = live_unit(conn, unit_id)
    own = _unit_matrix(conn, unit_id)
    if own is None:
        return []
    vectors: dict[str, list[np.ndarray]] = {}
    for row in conn.execute(UNIT_VECTORS_SQL, (embedding.EMBEDDING_MODEL, embedding.EMBEDDING_MODEL_VERSION, unit["source_id"])).fetchall():
        vectors.setdefault(row["unit_id"], []).append(blob_vector(row["vector"]))
    scored = sorted(
        ((other_id, _top_pairs_mean(own @ np.vstack(rows).T)) for other_id, rows in vectors.items()),
        key=lambda pair: -pair[1],
    )[:k]
    return [_related(conn, other_id, score) for other_id, score in scored]


def _related(conn: sqlite3.Connection, unit_id: str, score: float) -> RelatedUnit:
    unit = conn.execute("SELECT * FROM unit WHERE id = ?", (unit_id,)).fetchone()
    return RelatedUnit(
        unit_id=unit_id,
        title=unit["title"],
        unit_path=unit_path(conn, unit),
        source_id=unit["source_id"],
        score=score,
    )
