import sqlite3

from pydantic import BaseModel

from organon.api.registry import OpContext, operation
from organon.errors import ErrorCode, NotFound
from organon.store.db import open_subject
from organon.store.registry_file import RegistryFile, SubjectKind

VIEW_TABLES: dict[str, tuple[str, ...]] = {
    "source": ("biblio_arquivo", "gravacao"),
    "unit": ("biblio_secao",),
    "passage": ("biblio_paragrafo",),
    "item": ("questao",),
    "item_schedule": ("card_estado",),
    "input": ("resposta",),
    "session": ("sessao_estudo",),
    "pa_grade": ("resposta",),
    "pa_item_flag": ("questao_invalida", "questao_feedback"),
    "pa_plan_day": ("agenda",),
}


def _count(conn: sqlite3.Connection, name: str) -> int:
    return int(conn.execute(f'SELECT count(*) FROM "{name}"').fetchone()[0])


def view_counts(conn: sqlite3.Connection) -> dict[str, int]:
    return {view: _count(conn, view) for view in VIEW_TABLES}


def table_counts(conn: sqlite3.Connection) -> dict[str, int]:
    tables = dict.fromkeys(table for group in VIEW_TABLES.values() for table in group)
    return {table: _count(conn, table) for table in tables}


class LegacyCountsInput(BaseModel):
    subject_id: str


class LegacyCountsOutput(BaseModel):
    views: dict[str, int]
    tables: dict[str, int]


def _require_legacy(context: OpContext, subject_id: str) -> None:
    entry = RegistryFile(context.settings.home).find(subject_id)
    if entry is None or entry.kind != SubjectKind.LEGACY:
        raise NotFound(ErrorCode.UNKNOWN_SUBJECT, f"no legacy subject {subject_id}", "subject_id")


@operation("get_legacy_counts", who={"agent"}, writes=False)
def get_legacy_counts(body: LegacyCountsInput, context: OpContext) -> LegacyCountsOutput:
    _require_legacy(context, body.subject_id)
    conn = open_subject(context.settings.home, body.subject_id)
    try:
        return LegacyCountsOutput(views=view_counts(conn), tables=table_counts(conn))
    finally:
        conn.close()
