import json
import sqlite3

from pydantic import BaseModel, Field

from organon.api.registry import OpContext, operation
from organon.corpus import embedding
from organon.corpus import search as corpus_search
from organon.corpus.index import INDEX_JOB, IndexJobArgs
from organon.corpus.search import RelatedUnit, Scope, SearchMode, SearchOut, SearchRequest, SearchWarning
from organon.corpus.synonyms import load_pairs
from organon.ops.corpus import JobOut, subject_db
from organon.store.db import subject_dir

MAX_TOKENS_PARAM = "search.max_tokens"
DEFAULT_MAX_TOKENS = 1000
MIN_MAX_TOKENS = 50
MAX_MAX_TOKENS = 4000
MAX_QUERY = 1000
DEFAULT_K = 8
MAX_K = 50
DEFAULT_RELATED_K = 5
MAX_RELATED_K = 20


class SearchIn(BaseModel):
    subject_id: str
    query: str = Field(min_length=1, max_length=MAX_QUERY)
    scope: Scope | None = None
    mode: SearchMode = SearchMode.HYBRID
    k: int = Field(default=DEFAULT_K, ge=1, le=MAX_K)
    rerank: bool = embedding.RERANK_DEFAULT
    max_tokens: int | None = Field(default=None, ge=MIN_MAX_TOKENS, le=MAX_MAX_TOKENS)


class RelatedUnitsIn(BaseModel):
    subject_id: str
    unit_id: str
    k: int = Field(default=DEFAULT_RELATED_K, ge=1, le=MAX_RELATED_K)


class RelatedUnitsOut(BaseModel):
    units: list[RelatedUnit]
    warnings: list[SearchWarning] = []


class RebuildIndexIn(BaseModel):
    subject_id: str


def default_max_tokens(conn: sqlite3.Connection) -> int:
    row = conn.execute("SELECT value_json FROM param WHERE key = ?", (MAX_TOKENS_PARAM,)).fetchone()
    return DEFAULT_MAX_TOKENS if row is None else int(json.loads(row["value_json"]))


@operation("search", who={"agent"}, writes=False)
def search(body: SearchIn, context: OpContext) -> SearchOut:
    with subject_db(context.settings, body.subject_id) as conn:
        request = SearchRequest(
            query=body.query,
            mode=body.mode,
            k=body.k,
            rerank=body.rerank,
            max_tokens=body.max_tokens or default_max_tokens(conn),
            scope=body.scope or Scope(),
            synonyms=load_pairs(subject_dir(context.settings.home, body.subject_id)),
        )
        return corpus_search.search(conn, request)


@operation("related_units", who={"agent"}, writes=False)
def related_units(body: RelatedUnitsIn, context: OpContext) -> RelatedUnitsOut:
    with subject_db(context.settings, body.subject_id) as conn:
        units = corpus_search.related_units(conn, body.unit_id, body.k)
        missing = not units and not corpus_search.unit_has_vectors(conn, body.unit_id)
        return RelatedUnitsOut(units=units, warnings=[SearchWarning.NO_VECTORS] if missing else [])


@operation("rebuild_index", who={"agent"}, writes=True)
def rebuild_index(body: RebuildIndexIn, context: OpContext) -> JobOut:
    with subject_db(context.settings, body.subject_id):
        pass
    args = IndexJobArgs(subject_id=body.subject_id)
    return JobOut(job_id=context.runner.submit(body.subject_id, INDEX_JOB, args.model_dump()))
