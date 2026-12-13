import json
import logging
import secrets
import sqlite3
import threading
from dataclasses import replace
from datetime import date, datetime, time, timedelta
from enum import StrEnum
from pathlib import Path
from typing import Any

from pydantic import BaseModel, JsonValue

from organon import clock
from organon.engine import params, scheduler
from organon.engine.recorder import InputContext
from organon.engine.pretest import new_units, pretest_entries
from organon.engine.session_builder import (
    Candidate,
    Device,
    Group,
    SessionEntry,
    build_session,
    runnable_item_ids,
)
from organon.engine.session_queue import QueueEntry
from organon.items.flag_filter import not_flagged
from organon.engine.variant_state import variants_for
from organon.jobs.runner import JobRunner, ProgressReporter, queue_job
from organon.plugins.catalog import ItemTypeInfo, item_types_for_path
from organon.plugins.services import available_services
from organon.settings import Settings
from organon.speech.ahead import make_speech_ready
from organon.store.paths import path_database
from organon.store.registry_file import RegistryFile

PREBUILD_JOB = "prebuild"
PREPARED_ID_PREFIX = "ps-"
ID_BYTES = 6
DEVICES: tuple[Device, ...] = ("phone", "computer")
NIGHTLY_HOUR = 3
TIMER_SECONDS = 600.0
COMMIT_GRACE_SECONDS = 1.0
STUDY_PARAM_PREFIX = "study."

LOGGER = logging.getLogger(__name__)

_queued_signal = threading.Event()


class PreparedState(StrEnum):
    READY = "ready"
    STARTED = "started"
    STALE = "stale"


class StudyParams(BaseModel):
    new_items_per_day: int = 20
    relearn_new: int = 3
    relearn_review: int = 1


class PreparedEntries(BaseModel):
    items: list[QueueEntry]
    pretest: list[QueueEntry]


class PrebuildArgs(BaseModel):
    path_id: str
    days: list[date]


class PrebuildResult(BaseModel):
    prepared_ids: list[str]


def load_study_params(conn: sqlite3.Connection) -> StudyParams:
    names = list(StudyParams.model_fields)
    rows = conn.execute(
        "SELECT key, value_json FROM param WHERE key IN (SELECT value FROM json_each(?))",
        (json.dumps([STUDY_PARAM_PREFIX + name for name in names]),),
    ).fetchall()
    return StudyParams.model_validate(
        {
            row["key"].removeprefix(STUDY_PARAM_PREFIX): json.loads(row["value_json"])
            for row in rows
        }
    )


def card_state(row: sqlite3.Row) -> scheduler.CardState:
    return scheduler.CardState(
        fsrs_json=row["fsrs_json"],
        due=datetime.fromisoformat(row["due"]),
        stability=row["stability"],
        difficulty=row["difficulty"],
        reps=row["reps"],
        lapses=row["lapses"],
        last_review=datetime.fromisoformat(row["last_review"])
        if row["last_review"]
        else None,
    )


def day_end_of(day: date) -> datetime:
    return datetime.combine(day + timedelta(days=1), time(0), tzinfo=clock.now().tzinfo)


def _candidate_rows(conn: sqlite3.Connection, path_id: str) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT i.id, i.unit_id, i.type_id, i.type_major, i.created_at, pu.ordinal, s.item_id AS scheduled,"
        " s.fsrs_json, s.due, s.stability, s.difficulty, s.reps, s.lapses, s.last_review"
        " FROM item i JOIN path p ON p.id = i.path_id"
        " JOIN path_unit pu ON pu.path_id = p.id AND pu.version = p.current_version AND pu.unit_id = i.unit_id"
        " LEFT JOIN item_schedule s ON s.item_id = i.id"
        " WHERE i.path_id = ? AND i.status = 'active' AND " + not_flagged("i.id") + " ORDER BY i.rowid",
        (path_id,),
    ).fetchall()


def _candidate(
    row: sqlite3.Row,
    info: ItemTypeInfo,
    started: set[str],
    at: datetime,
    parameters: list[float],
) -> Candidate:
    state = card_state(row) if row["scheduled"] else None
    return Candidate(
        item_id=row["id"],
        unit_id=row["unit_id"],
        unit_ordinal=row["ordinal"],
        created_at=datetime.fromisoformat(row["created_at"]),
        is_new=state is None,
        due=state.due if state else None,
        retrievability=scheduler.retrievability(state, at, parameters) if state else None,
        needs_devices=frozenset(info.needs.devices),
        needs_services=frozenset(info.needs.services),
        unit_started=row["unit_id"] in started,
    )


def load_candidates(
    conn: sqlite3.Connection, path_id: str, home: Path, at: datetime
) -> list[Candidate]:
    types = {info.type: info for info in item_types_for_path(conn, path_id, home)}
    rows = _candidate_rows(conn, path_id)
    started = {row["unit_id"] for row in rows if row["scheduled"]}
    parameters, _ = params.current_parameters(conn)
    return [
        _candidate(row, types[f"{row['type_id']}@{row['type_major']}"], started, at, parameters)
        for row in rows
        if f"{row['type_id']}@{row['type_major']}" in types
        and types[f"{row['type_id']}@{row['type_major']}"].context != InputContext.PRACTICE
    ]


def load_groups(conn: sqlite3.Connection, path_id: str) -> list[Group]:
    rows = conn.execute(
        "SELECT g.group_id, g.kind, g.member_kind, g.member_id FROM path_group g"
        " JOIN path p ON p.id = g.path_id AND p.current_version = g.version WHERE g.path_id = ? ORDER BY g.rowid",
        (path_id,),
    ).fetchall()
    members: dict[str, list[sqlite3.Row]] = {}
    for row in rows:
        members = {**members, row["group_id"]: [*members.get(row["group_id"], []), row]}
    return [
        Group(
            group_id=group_id,
            kind=found[0]["kind"],
            member_kind=found[0]["member_kind"],
            members=tuple(row["member_id"] for row in found),
        )
        for group_id, found in members.items()
    ]


def _entry_json(entry: SessionEntry) -> dict[str, JsonValue]:
    return {
        "item_id": entry.item_id,
        "unit_id": entry.unit_id,
        "context": entry.context,
        "is_new": entry.is_new,
        "media": [],
        "variant": entry.variant,
    }


def _entries_json(
    entries: list[SessionEntry], variants: dict[str, dict[str, JsonValue]]
) -> str:
    return json.dumps(
        [_entry_json(replace(entry, variant=variants.get(entry.item_id))) for entry in entries],
        ensure_ascii=False,
    )


def prepared_entries(row: sqlite3.Row) -> PreparedEntries:
    return PreparedEntries(
        items=[QueueEntry.model_validate(entry) for entry in json.loads(row["items_json"])],
        pretest=[QueueEntry.model_validate(entry) for entry in json.loads(row["pretest_json"])],
    )


def _store_prepared(
    conn: sqlite3.Connection, path_id: str, day: date, device: Device, items_json: str, pretest_json: str
) -> str:
    conn.execute(
        "INSERT INTO prepared_session (id, path_id, day, device, built_at, items_json, pretest_json, state)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT (path_id, day, device) DO UPDATE SET"
        " built_at = excluded.built_at, items_json = excluded.items_json,"
        " pretest_json = excluded.pretest_json, state = excluded.state"
        " WHERE prepared_session.state <> ?",
        (
            PREPARED_ID_PREFIX + secrets.token_hex(ID_BYTES),
            path_id,
            day.isoformat(),
            device,
            clock.now().isoformat(),
            items_json,
            pretest_json,
            PreparedState.READY,
            PreparedState.STARTED,
        ),
    )
    row = conn.execute(
        "SELECT id FROM prepared_session WHERE path_id = ? AND day = ? AND device = ?",
        (path_id, day.isoformat(), device),
    ).fetchone()
    return row["id"]


def _pretest(
    conn: sqlite3.Connection, path_id: str, candidates: list[Candidate], device: Device, services: frozenset[str]
) -> list[SessionEntry]:
    runnable = runnable_item_ids(candidates, device, services)
    return [
        entry for entry in pretest_entries(conn, path_id, new_units(conn, path_id)) if entry.item_id in runnable
    ]


def build_prepared(
    conn: sqlite3.Connection,
    path_id: str,
    day: date,
    device: Device,
    home: Path,
    services: frozenset[str],
) -> str:
    day_end = day_end_of(day)
    candidates = load_candidates(conn, path_id, home, day_end)
    entries = build_session(
        candidates,
        device,
        load_groups(conn, path_id),
        day_end,
        load_study_params(conn).new_items_per_day,
        services,
    )
    pretest = _pretest(conn, path_id, candidates, device, services)
    variants = variants_for(conn, [entry.item_id for entry in [*entries, *pretest]])
    items_json = _entries_json(entries, variants)
    pretest_json = _entries_json(pretest, variants)
    return _store_prepared(conn, path_id, day, device, items_json, pretest_json)


def prebuild_days(
    conn: sqlite3.Connection, path_id: str, days: list[date], home: Path
) -> list[str]:
    services = frozenset(available_services())
    return [
        build_prepared(conn, path_id, day, device, home, services)
        for day in days
        for device in DEVICES
    ]


def prebuild_job(
    settings: Settings, runner: JobRunner, conn: sqlite3.Connection, args: Any, progress: ProgressReporter
) -> JsonValue:
    wanted = PrebuildArgs.model_validate(args)
    conn.execute("BEGIN IMMEDIATE")
    prepared_ids = prebuild_days(conn, wanted.path_id, wanted.days, settings.home)
    conn.commit()
    make_speech_ready(conn, runner, prepared_ids)
    return PrebuildResult(prepared_ids=prepared_ids).model_dump()


def mark_stale(conn: sqlite3.Connection, path_id: str) -> None:
    conn.execute(
        "UPDATE prepared_session SET state = ? WHERE path_id = ? AND state = ?",
        (PreparedState.STALE, path_id, PreparedState.READY),
    )


def _days_with_ready_rows(conn: sqlite3.Connection, path_id: str) -> list[str]:
    today = clock.now().date()
    days = [today.isoformat(), (today + timedelta(days=1)).isoformat()]
    rows = conn.execute(
        "SELECT DISTINCT day FROM prepared_session WHERE path_id = ? AND state = ?"
        " AND day IN (SELECT value FROM json_each(?)) ORDER BY day",
        (path_id, PreparedState.READY, json.dumps(days)),
    ).fetchall()
    return [row["day"] for row in rows]


def queue_prebuild(conn: sqlite3.Connection, path_id: str) -> str | None:
    days = _days_with_ready_rows(conn, path_id)
    if not days:
        return None
    job_id = queue_job(conn, PREBUILD_JOB, {"path_id": path_id, "days": days})
    _queued_signal.set()
    return job_id


def _has_ready_row(home: Path, subject_id: str, path_id: str, day: date) -> bool:
    with path_database(home, subject_id) as conn:
        row = conn.execute(
            "SELECT 1 FROM prepared_session WHERE path_id = ? AND day = ? AND state = ?",
            (path_id, day.isoformat(), PreparedState.READY),
        ).fetchone()
    return row is not None


class PrebuildTimer:
    def __init__(self, settings: Settings, runner: JobRunner) -> None:
        self._settings = settings
        self._runner = runner
        self._stopping = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        self._stopping.clear()
        self._thread = threading.Thread(
            target=self._loop, name="organon-prebuild-timer", daemon=True
        )
        self._thread.start()

    def stop(self) -> None:
        self._stopping.set()
        _queued_signal.set()
        if self._thread is not None:
            self._thread.join()
        self._thread = None
        _queued_signal.clear()

    def _loop(self) -> None:
        while not self._stopping.is_set():
            _queued_signal.wait(TIMER_SECONDS)
            if self._stopping.wait(COMMIT_GRACE_SECONDS):
                return
            _queued_signal.clear()
            self._tick()

    def _tick(self) -> None:
        try:
            if not self._settings.test_mode:
                self.submit_nightly()
            self._runner.wake_queued()
        except Exception:
            LOGGER.exception("prebuild timer tick failed")

    def submit_nightly(self) -> str | None:
        now = clock.now()
        active = RegistryFile(self._settings.home).active()
        if now.hour < NIGHTLY_HOUR or active is None:
            return None
        tomorrow = now.date() + timedelta(days=1)
        if _has_ready_row(
            self._settings.home, active.subject_id, active.path_id, tomorrow
        ):
            return None
        args = {"path_id": active.path_id, "days": [tomorrow.isoformat()]}
        return self._runner.submit(active.subject_id, PREBUILD_JOB, args)
