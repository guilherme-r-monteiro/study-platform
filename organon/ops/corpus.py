import json
import re
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager

from pydantic import BaseModel, Field, JsonValue, field_validator, model_validator

from organon.api.registry import OpContext, operation
from organon.corpus import edits, index, outline, reader
from organon.corpus.edits import ARGS_MODELS, EditOp, EditStructureOut, MergeArgs
from organon.corpus.params import save_params
from organon.corpus.pipeline import INGEST_JOB, IngestJobArgs
from organon.corpus.report import IngestReport
from organon.corpus.unit_store import live_unit, require_source
from organon.errors import ErrorCode, NotFound
from organon.settings import Settings
from organon.store.db import open_subject
from organon.store.registry_file import RegistryFile

MAX_DEPTH = 20
MAX_NEIGHBORS = 10
MAX_REASON = 500


class GetOutlineIn(BaseModel):
    subject_id: str
    source_id: str | None = None
    depth: int = Field(default=MAX_DEPTH, ge=1, le=MAX_DEPTH)
    with_cards: bool = False


class GetOutlineOut(BaseModel):
    units: list[outline.UnitNode]


class GetUnitIn(BaseModel):
    subject_id: str
    unit_id: str
    format: reader.UnitFormat


class GetPassageIn(BaseModel):
    subject_id: str
    passage_id: str


class GetContextIn(BaseModel):
    subject_id: str
    passage_id: str
    before: int = Field(default=1, ge=0, le=MAX_NEIGHBORS)
    after: int = Field(default=1, ge=0, le=MAX_NEIGHBORS)


class EditStructureIn(BaseModel):
    subject_id: str
    op: EditOp
    args: dict[str, JsonValue]
    reason: str = Field(min_length=1, max_length=MAX_REASON)

    @model_validator(mode="after")
    def args_fit_op(self) -> "EditStructureIn":
        ARGS_MODELS[self.op].model_validate(self.args)
        return self


class SourceIn(BaseModel):
    subject_id: str
    source_id: str


class ReingestIn(SourceIn):
    ingestor: str | None = None


class JobOut(BaseModel):
    job_id: str


class UpdateCorpusParamsIn(BaseModel):
    subject_id: str
    leaf_min_words: int | None = Field(default=None, ge=1)
    leaf_max_words: int | None = Field(default=None, ge=1)
    leaf_min_seconds: int | None = Field(default=None, ge=1)
    leaf_max_seconds: int | None = Field(default=None, ge=1)
    numbering_patterns: list[str] | None = None

    @field_validator("numbering_patterns")
    @classmethod
    def patterns_compile(cls, patterns: list[str] | None) -> list[str] | None:
        for pattern in patterns or []:
            try:
                re.compile(pattern)
            except re.error as error:
                raise ValueError(f"{pattern!r} is not a regular expression: {error}") from error
        return patterns


class CorpusParamsOut(BaseModel):
    leaf_min_words: int
    leaf_max_words: int
    leaf_min_seconds: int
    leaf_max_seconds: int
    numbering_patterns: list[str]


class UpdateCorpusParamsOut(BaseModel):
    params: CorpusParamsOut


@contextmanager
def subject_db(settings: Settings, subject_id: str) -> Iterator[sqlite3.Connection]:
    if RegistryFile(settings.home).find(subject_id) is None:
        raise NotFound(
            ErrorCode.UNKNOWN_SUBJECT, f"no subject {subject_id}", "subject_id"
        )
    conn = open_subject(settings.home, subject_id)
    try:
        yield conn
    finally:
        conn.close()


@operation("get_outline", who={"agent", "web"}, writes=False)
def get_outline(body: GetOutlineIn, context: OpContext) -> GetOutlineOut:
    with subject_db(context.settings, body.subject_id) as conn:
        if body.source_id is not None:
            require_source(conn, body.source_id)
        return GetOutlineOut(
            units=outline.get_outline(conn, body.source_id, body.depth, body.with_cards)
        )


@operation("get_unit", who={"agent", "web"}, writes=False)
def get_unit(body: GetUnitIn, context: OpContext) -> reader.UnitOut:
    with subject_db(context.settings, body.subject_id) as conn:
        return reader.get_unit(conn, body.subject_id, body.unit_id, body.format)


@operation("get_passage", who={"agent", "web"}, writes=False)
def get_passage(body: GetPassageIn, context: OpContext) -> reader.PassageDetail:
    with subject_db(context.settings, body.subject_id) as conn:
        return reader.get_passage(conn, body.passage_id)


@operation("get_context", who={"agent", "web"}, writes=False)
def get_context(body: GetContextIn, context: OpContext) -> reader.ContextOut:
    with subject_db(context.settings, body.subject_id) as conn:
        return reader.get_context(conn, body.passage_id, body.before, body.after)


def _first_edited_unit(body: EditStructureIn) -> str:
    if body.op == EditOp.MERGE:
        return MergeArgs.model_validate(body.args).unit_ids[0]
    return str(body.args.get("unit_id"))


@operation("edit_structure", who={"agent"}, writes=True)
def edit_structure(body: EditStructureIn, context: OpContext) -> EditStructureOut:
    with subject_db(context.settings, body.subject_id) as conn:
        source_id = live_unit(conn, _first_edited_unit(body))["source_id"]
        saved = index.saved_vectors(conn, source_id)
        result = edits.edit_structure(conn, body.op, body.args, body.reason)
        index.refresh_after_edit(conn, source_id, saved)
        return result


@operation("get_ingest_report", who={"agent"}, writes=False)
def get_ingest_report(body: SourceIn, context: OpContext) -> IngestReport:
    with subject_db(context.settings, body.subject_id) as conn:
        require_source(conn, body.source_id)
        row = conn.execute(
            "SELECT report_json FROM ingest_run WHERE source_id = ? ORDER BY started_at DESC, rowid DESC LIMIT 1",
            (body.source_id,),
        ).fetchone()
    if row is None:
        raise NotFound(
            ErrorCode.UNKNOWN_SOURCE,
            f"source {body.source_id} has no ingest run",
            "source_id",
        )
    return IngestReport.model_validate(json.loads(row["report_json"]))


@operation("reingest_source", who={"agent"}, writes=True)
def reingest_source(body: ReingestIn, context: OpContext) -> JobOut:
    with subject_db(context.settings, body.subject_id) as conn:
        require_source(conn, body.source_id)
    args = IngestJobArgs(
        subject_id=body.subject_id, source_id=body.source_id, ingestor=body.ingestor
    )
    return JobOut(
        job_id=context.runner.submit(body.subject_id, INGEST_JOB, args.model_dump())
    )


@operation("update_corpus_params", who={"agent"}, writes=True)
def update_corpus_params(
    body: UpdateCorpusParamsIn, context: OpContext
) -> UpdateCorpusParamsOut:
    changes = body.model_dump(exclude={"subject_id"}, exclude_none=True)
    with subject_db(context.settings, body.subject_id) as conn:
        params = save_params(conn, changes)
    return UpdateCorpusParamsOut(
        params=CorpusParamsOut.model_validate(params.model_dump())
    )
