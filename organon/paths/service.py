import json
import sqlite3
from datetime import date
from enum import StrEnum
from itertools import groupby
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, JsonValue

from organon import clock
from organon.corpus.outline import minutes_of
from organon.errors import Conflict, ErrorCode, Invalid, NotFound
from organon.paths import hooks
from organon.paths.validate import MemberKind, PathError, validate
from organon.plugins.host import enable_core_types
from organon.store.registry_file import ActivePath

DEFAULT_RETENTION = 0.90
MIN_RETENTION = 0.80
MAX_RETENTION = 0.95
MAX_MINUTES = 1440
BCP47_PATTERN = r"^[A-Za-z]{2,8}(-[A-Za-z0-9]{1,8})*$"


class GroupKind(StrEnum):
    CONFUSABLE = "confusable"
    SKILL = "skill"


class WeekMinutes(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mon: int = Field(ge=0, le=MAX_MINUTES)
    tue: int = Field(ge=0, le=MAX_MINUTES)
    wed: int = Field(ge=0, le=MAX_MINUTES)
    thu: int = Field(ge=0, le=MAX_MINUTES)
    fri: int = Field(ge=0, le=MAX_MINUTES)
    sat: int = Field(ge=0, le=MAX_MINUTES)
    sun: int = Field(ge=0, le=MAX_MINUTES)

    @classmethod
    def every_day(cls, minutes: int) -> Self:
        return cls.model_validate(dict.fromkeys(cls.model_fields, minutes))

    def by_weekday(self) -> list[int]:
        return list(self.model_dump().values())


class TimeTarget(BaseModel):
    model_config = ConfigDict(extra="forbid")

    valid_from: date
    minutes: WeekMinutes


class Voice(BaseModel):
    model_config = ConfigDict(extra="forbid")

    voice: str = Field(min_length=1, max_length=64)
    language: str = Field(min_length=2, max_length=35, pattern=BCP47_PATTERN)


class Group(BaseModel):
    group_id: str
    kind: GroupKind
    member_kind: MemberKind
    members: list[str]


class PathDocument(BaseModel):
    id: str
    title: str
    goal: str
    deadline: date | None = None
    time_target: TimeTarget
    desired_retention: float = DEFAULT_RETENTION
    units: list[str]
    groups: list[Group] = []
    voice: Voice | None = None


class SettingsChange(BaseModel):
    deadline: date | None = None
    time_target: TimeTarget | None = None
    voice: Voice | None = None
    desired_retention: float | None = Field(default=None, ge=MIN_RETENTION, le=MAX_RETENTION)


class PathSettings(BaseModel):
    path_id: str
    deadline: date | None
    desired_retention: float
    time_target: TimeTarget
    voice: Voice | None


class PathUnit(BaseModel):
    unit_id: str
    ordinal: int
    title: str
    minutes: float


class PathDetail(PathSettings):
    subject_id: str
    version: int
    current_version: int
    title: str
    goal: str
    time_target_history: list[TimeTarget]
    units: list[PathUnit]
    groups: list[Group]
    active: bool
    submitted_at: str


class PathSummary(BaseModel):
    path_id: str
    title: str
    goal: str
    deadline: date | None
    version: int
    unit_count: int
    active: bool


class PutResult(BaseModel):
    path_id: str
    version: int


class PathRejected(Invalid):
    def __init__(self, errors: list[PathError]) -> None:
        super().__init__(ErrorCode.SCHEMA_VIOLATION, "the path document did not pass its checks")
        self._errors = errors

    def entries(self) -> list[PathError]:
        return self._errors


def _current_version(conn: sqlite3.Connection, path_id: str) -> int | None:
    row = conn.execute("SELECT current_version FROM path WHERE id = ?", (path_id,)).fetchone()
    return None if row is None else row[0]


def _require_path(conn: sqlite3.Connection, path_id: str) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM path WHERE id = ? AND current_version IS NOT NULL", (path_id,)).fetchone()
    if row is None:
        raise NotFound(ErrorCode.UNKNOWN_PATH, f"no path {path_id}", "path_id")
    return row


def _is_active(active: ActivePath | None, subject_id: str, path_id: str) -> bool:
    return active == ActivePath(subject_id=subject_id, path_id=path_id)


def _time_target_history(conn: sqlite3.Connection, path_id: str) -> list[TimeTarget]:
    rows = conn.execute(
        "SELECT valid_from, minutes FROM time_target WHERE path_id = ? ORDER BY valid_from, weekday", (path_id,)
    ).fetchall()
    return [
        TimeTarget(
            valid_from=valid_from,
            minutes=WeekMinutes.model_validate(dict(zip(WeekMinutes.model_fields, (row[1] for row in week)))),
        )
        for valid_from, week in groupby(rows, key=lambda row: row[0])
    ]


def current_time_target(conn: sqlite3.Connection, path_id: str, day: date) -> TimeTarget | None:
    started = [target for target in _time_target_history(conn, path_id) if target.valid_from <= day]
    return started[-1] if started else None


def _shown_time_target(conn: sqlite3.Connection, path_id: str) -> TimeTarget:
    current = current_time_target(conn, path_id, clock.now().date())
    return current or _time_target_history(conn, path_id)[0]


def _save_time_target(conn: sqlite3.Connection, path_id: str, target: TimeTarget) -> None:
    conn.executemany(
        "INSERT OR REPLACE INTO time_target (path_id, weekday, minutes, valid_from) VALUES (?, ?, ?, ?)",
        [
            (path_id, weekday, minutes, target.valid_from.isoformat())
            for weekday, minutes in enumerate(target.minutes.by_weekday())
        ],
    )


def _iso(day: date | None) -> str | None:
    return None if day is None else day.isoformat()


def _save_path_row(conn: sqlite3.Connection, document: PathDocument, version: int) -> None:
    conn.execute(
        "INSERT INTO path (id, title, goal, deadline, desired_retention, voice, voice_language, current_version)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?)"
        " ON CONFLICT (id) DO UPDATE SET title = excluded.title, goal = excluded.goal, deadline = excluded.deadline,"
        " desired_retention = excluded.desired_retention, voice = excluded.voice,"
        " voice_language = excluded.voice_language, current_version = excluded.current_version",
        (
            document.id,
            document.title,
            document.goal,
            _iso(document.deadline),
            document.desired_retention,
            document.voice.voice if document.voice else None,
            document.voice.language if document.voice else None,
            version,
        ),
    )


def _save_version(
    conn: sqlite3.Connection, document: PathDocument, raw: dict[str, JsonValue], version: int
) -> None:
    conn.execute(
        "INSERT INTO path_version (path_id, version, document_json, submitted_at) VALUES (?, ?, ?, ?)",
        (document.id, version, json.dumps(raw, ensure_ascii=False), clock.now().isoformat()),
    )
    conn.executemany(
        "INSERT INTO path_unit (path_id, version, ordinal, unit_id) VALUES (?, ?, ?, ?)",
        [(document.id, version, ordinal, unit_id) for ordinal, unit_id in enumerate(document.units)],
    )
    conn.executemany(
        "INSERT INTO path_group (path_id, version, group_id, kind, member_kind, member_id) VALUES (?, ?, ?, ?, ?, ?)",
        [
            (document.id, version, group.group_id, group.kind, group.member_kind, member)
            for group in document.groups
            for member in group.members
        ],
    )


def put_path(conn: sqlite3.Connection, raw: dict[str, JsonValue], base_version: int | None) -> PutResult:
    conn.execute("BEGIN IMMEDIATE")
    path_id = raw.get("id")
    current = _current_version(conn, path_id) if isinstance(path_id, str) else None
    errors = validate(raw, conn, path_exists=current is not None)
    if errors:
        raise PathRejected(errors)
    document = PathDocument.model_validate(raw)
    if base_version is not None and base_version != current:
        message = f"base_version {base_version} is not the current version {current}"
        raise Conflict(ErrorCode.VERSION_CONFLICT, message, "base_version")
    version = (current or 0) + 1
    _save_path_row(conn, document, version)
    _save_version(conn, document, raw, version)
    if current is None or document.time_target != _shown_time_target(conn, document.id):
        _save_time_target(conn, document.id, document.time_target)
    if current is None:
        enable_core_types(conn, document.id)
    hooks.after_new_version(conn, document.id, version, document.units)
    return PutResult(path_id=document.id, version=version)


def _voice(row: sqlite3.Row) -> Voice | None:
    if row["voice"] is None:
        return None
    return Voice(voice=row["voice"], language=row["voice_language"])


def _settings(conn: sqlite3.Connection, row: sqlite3.Row) -> PathSettings:
    return PathSettings(
        path_id=row["id"],
        deadline=row["deadline"],
        desired_retention=row["desired_retention"],
        time_target=_shown_time_target(conn, row["id"]),
        voice=_voice(row),
    )


def _units(conn: sqlite3.Connection, path_id: str, version: int) -> list[PathUnit]:
    rows = conn.execute(
        "SELECT p.unit_id, p.ordinal, u.title, u.words, u.seconds FROM path_unit p JOIN unit u ON u.id = p.unit_id"
        " WHERE p.path_id = ? AND p.version = ? ORDER BY p.ordinal",
        (path_id, version),
    ).fetchall()
    return [
        PathUnit(
            unit_id=row["unit_id"],
            ordinal=row["ordinal"],
            title=row["title"],
            minutes=minutes_of(row["words"], row["seconds"]),
        )
        for row in rows
    ]


def get_path(
    conn: sqlite3.Connection, subject_id: str, path_id: str, version: int | None, active: ActivePath | None
) -> PathDetail:
    row = _require_path(conn, path_id)
    wanted = row["current_version"] if version is None else version
    stored = conn.execute(
        "SELECT document_json, submitted_at FROM path_version WHERE path_id = ? AND version = ?", (path_id, wanted)
    ).fetchone()
    if stored is None:
        raise NotFound(ErrorCode.UNKNOWN_PATH, f"path {path_id} has no version {wanted}", "version")
    document = PathDocument.model_validate_json(stored["document_json"])
    return PathDetail(
        **dict(_settings(conn, row)),
        subject_id=subject_id,
        version=wanted,
        current_version=row["current_version"],
        title=document.title,
        goal=document.goal,
        time_target_history=_time_target_history(conn, path_id),
        units=_units(conn, path_id, wanted),
        groups=document.groups,
        active=_is_active(active, subject_id, path_id),
        submitted_at=stored["submitted_at"],
    )


def list_paths(conn: sqlite3.Connection, subject_id: str, active: ActivePath | None) -> list[PathSummary]:
    rows = conn.execute(
        "SELECT p.id, p.title, p.goal, p.deadline, p.current_version, count(u.unit_id) AS unit_count"
        " FROM path p LEFT JOIN path_unit u ON u.path_id = p.id AND u.version = p.current_version"
        " WHERE p.current_version IS NOT NULL GROUP BY p.id ORDER BY p.rowid"
    ).fetchall()
    return [
        PathSummary(
            path_id=row["id"],
            title=row["title"],
            goal=row["goal"],
            deadline=row["deadline"],
            version=row["current_version"],
            unit_count=row["unit_count"],
            active=_is_active(active, subject_id, row["id"]),
        )
        for row in rows
    ]


def set_active_path(conn: sqlite3.Connection, path_id: str) -> None:
    _require_path(conn, path_id)


def update_path_settings(conn: sqlite3.Connection, path_id: str, change: SettingsChange) -> PathSettings:
    conn.execute("BEGIN IMMEDIATE")
    _require_path(conn, path_id)
    if "deadline" in change.model_fields_set:
        conn.execute("UPDATE path SET deadline = ? WHERE id = ?", (_iso(change.deadline), path_id))
    if change.desired_retention is not None:
        conn.execute("UPDATE path SET desired_retention = ? WHERE id = ?", (change.desired_retention, path_id))
    if change.voice is not None:
        conn.execute(
            "UPDATE path SET voice = ?, voice_language = ? WHERE id = ?",
            (change.voice.voice, change.voice.language, path_id),
        )
    if change.time_target is not None:
        _save_time_target(conn, path_id, change.time_target)
    return _settings(conn, _require_path(conn, path_id))
