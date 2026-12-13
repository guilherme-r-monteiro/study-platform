import json
import sqlite3

from pydantic import BaseModel

from organon.corpus.intake import all_sources
from organon.corpus.models import SourceOut
from organon.errors import ErrorCode, NotFound
from organon.store.registry_file import ActivePath, RegistryFile

UNITS_SQL = """
SELECT s.id AS source_id,
  COUNT(u.id) AS units,
  COALESCE(SUM(u.is_leaf), 0) AS leaves,
  COALESCE(SUM(CASE WHEN u.is_leaf = 1 THEN u.words END), 0) AS words,
  COALESCE(SUM(CASE WHEN u.is_leaf = 1 THEN u.seconds END), 0) AS seconds
FROM source s LEFT JOIN unit u ON u.source_id = s.id AND u.retired_at IS NULL
GROUP BY s.id ORDER BY s.rowid
"""

PATHS_SQL = """
SELECT p.id, p.title, p.goal, p.deadline, p.current_version,
  (SELECT json_group_array(unit_id) FROM
    (SELECT unit_id FROM path_unit WHERE path_id = p.id AND version = p.current_version ORDER BY ordinal)) AS unit_ids
FROM path p WHERE p.current_version IS NOT NULL ORDER BY p.rowid
"""


class SubjectOut(BaseModel):
    subject_id: str
    title: str
    language: str


class SourceUnits(BaseModel):
    source_id: str
    units: int
    leaves: int
    words: int
    seconds: float


class UnitCounts(BaseModel):
    count: int
    leaf_count: int
    by_source: list[SourceUnits]


class PathEntry(BaseModel):
    path_id: str
    title: str
    goal: str | None
    deadline: str | None
    current_version: int
    unit_ids: list[str]
    active: bool


class SubjectRecord(BaseModel):
    subject: SubjectOut
    sources: list[SourceOut]
    units: UnitCounts
    paths: list[PathEntry]


def _unit_counts(conn: sqlite3.Connection) -> UnitCounts:
    by_source = [SourceUnits(**dict(row)) for row in conn.execute(UNITS_SQL).fetchall()]
    return UnitCounts(
        count=sum(entry.units for entry in by_source),
        leaf_count=sum(entry.leaves for entry in by_source),
        by_source=by_source,
    )


def _paths(conn: sqlite3.Connection, subject_id: str, active: ActivePath | None) -> list[PathEntry]:
    return [
        PathEntry(
            path_id=row["id"],
            title=row["title"],
            goal=row["goal"],
            deadline=row["deadline"],
            current_version=row["current_version"],
            unit_ids=json.loads(row["unit_ids"]),
            active=active == ActivePath(subject_id=subject_id, path_id=row["id"]),
        )
        for row in conn.execute(PATHS_SQL).fetchall()
    ]


def subject_record(conn: sqlite3.Connection, registry: RegistryFile, subject_id: str) -> SubjectRecord:
    entry = registry.find(subject_id)
    if entry is None:
        raise NotFound(ErrorCode.UNKNOWN_SUBJECT, f"no subject {subject_id}", "subject_id")
    return SubjectRecord(
        subject=SubjectOut(subject_id=entry.subject_id, title=entry.title, language=entry.language),
        sources=all_sources(conn),
        units=_unit_counts(conn),
        paths=_paths(conn, subject_id, registry.active()),
    )
