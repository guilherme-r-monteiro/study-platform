import json
import sqlite3
from collections import defaultdict
from datetime import UTC, date, datetime, timedelta
from importlib.util import find_spec
from statistics import mean

from organon.engine import params
from organon.engine.prebuild import card_state
from organon.engine.scheduler import CardState
from organon.items.flag_filter import not_flagged
from organon.paths.service import DEFAULT_RETENTION
from organon.planner.available import available_minutes
from organon.planner.capacity import new_work_per_day
from organon.planner.deadline import (
    deadline_info,
    need_minutes,
    new_work_minutes_per_day,
)
from organon.planner.estimates import estimate_tasks
from organon.planner.fill import fill_days
from organon.planner.model import (
    HORIZON_DAYS,
    SECONDS_PER_MINUTE,
    DeadlineInfo,
    Estimates,
    NewItem,
    NewUnit,
    PlanDay,
    PlanInputs,
    PlannedCard,
    Roadmap,
    TaskKind,
)
from organon.planner.param_note import param_note
from organon.planner.retention import choose_retention
from organon.time import tracker

PAST_DAYS = 14
ESTIMATE_DAYS = 30
RECALL_SAMPLES = 3
ESTIMATE_CONTEXTS = ("review", "test")
OPTIMIZER_MODULES = ("fsrs.optimizer", "torch")

ITEMS_SQL = (
    "SELECT i.id, i.unit_id, i.type_id, i.type_major, s.item_id AS scheduled,"
    " s.fsrs_json, s.due, s.stability, s.difficulty, s.reps, s.lapses, s.last_review"
    " FROM item i JOIN path p ON p.id = i.path_id"
    " JOIN path_unit pu ON pu.path_id = p.id AND pu.version = p.current_version AND pu.unit_id = i.unit_id"
    " LEFT JOIN item_schedule s ON s.item_id = i.id"
    " WHERE i.path_id = ? AND i.status = 'active' AND "
    + not_flagged("i.id")
    + " ORDER BY pu.ordinal, i.rowid"
)
UNIT_CARDS_SQL = (
    "SELECT us.unit_id, us.fsrs_json, us.due, us.last_recall FROM unit_schedule us"
    " JOIN path p ON p.id = us.path_id"
    " JOIN path_unit pu ON pu.path_id = p.id AND pu.version = p.current_version AND pu.unit_id = us.unit_id"
    " WHERE us.path_id = ? ORDER BY pu.ordinal"
)
PATH_UNITS_SQL = (
    "SELECT u.id, u.words, u.seconds FROM path_unit pu JOIN path p ON p.id = pu.path_id AND pu.version = p.current_version"
    " JOIN unit u ON u.id = pu.unit_id WHERE pu.path_id = ? AND u.retired_at IS NULL ORDER BY pu.ordinal"
)
STARTED_UNITS_SQL = (
    "SELECT unit_id FROM unit_schedule WHERE path_id = :path"
    " UNION SELECT it.unit_id FROM item_schedule s JOIN item it ON it.id = s.item_id WHERE it.path_id = :path"
    " UNION SELECT i.unit_id FROM input i JOIN item it ON it.id = i.item_id WHERE it.path_id = :path"
)
INPUTS_SQL = (
    "SELECT i.item_id, i.started_at, i.seconds, it.type_id, it.type_major FROM input i JOIN item it ON it.id = i.item_id"
    " WHERE it.path_id = ? AND i.context IN (SELECT value FROM json_each(?)) ORDER BY i.started_at, i.rowid"
)
RECALLS_SQL = (
    "SELECT i.seconds FROM recall r JOIN input i ON i.id = r.input_id"
    " WHERE r.path_id = ? ORDER BY r.started_at DESC LIMIT ?"
)
PLAN_INSERT_SQL = (
    "INSERT INTO plan_day (path_id, computed_at, day, ordinal, task_kind, ref_id, minutes, reason_json)"
    " VALUES (?, ?, ?, ?, ?, ?, ?, ?)"
)


def optimizer_available() -> bool:
    try:
        return all(find_spec(name) is not None for name in OPTIMIZER_MODULES)
    except (ImportError, ValueError):
        return False


def _type_name(row: sqlite3.Row) -> str:
    return f"{row['type_id']}@{row['type_major']}"


def _local_day(at: datetime, now: datetime) -> date:
    return at.astimezone(now.tzinfo).date()


def _item_cards(rows: list[sqlite3.Row], now: datetime) -> list[PlannedCard]:
    return [
        PlannedCard(
            row["id"],
            TaskKind.ITEM_REVIEW,
            row["unit_id"],
            state,
            _local_day(state.due, now),
            _type_name(row),
        )
        for row in rows
        if row["scheduled"]
        for state in (card_state(row),)
    ]


def _unit_state(row: sqlite3.Row) -> CardState:
    stored = json.loads(row["fsrs_json"])
    return CardState(
        fsrs_json=row["fsrs_json"],
        due=datetime.fromisoformat(row["due"]),
        stability=stored.get("stability"),
        difficulty=stored.get("difficulty"),
        reps=0,
        lapses=0,
        last_review=datetime.fromisoformat(row["last_recall"])
        if row["last_recall"]
        else None,
    )


def _unit_cards(
    conn: sqlite3.Connection, path_id: str, now: datetime
) -> list[PlannedCard]:
    return [
        PlannedCard(
            row["unit_id"],
            TaskKind.UNIT_RECALL,
            row["unit_id"],
            state,
            _local_day(state.due, now),
        )
        for row in conn.execute(UNIT_CARDS_SQL, (path_id,))
        for state in (_unit_state(row),)
    ]


def _new_units(
    conn: sqlite3.Connection, path_id: str, new_items: list[NewItem]
) -> list[NewUnit]:
    started = {row[0] for row in conn.execute(STARTED_UNITS_SQL, {"path": path_id})}
    counts: defaultdict[str, int] = defaultdict(int)
    for item in new_items:
        counts[item.unit_id] += 1
    return [
        NewUnit(row["id"], row["words"], row["seconds"], counts[row["id"]])
        for row in conn.execute(PATH_UNITS_SQL, (path_id,))
        if row["id"] not in started
    ]


def _estimates(conn: sqlite3.Connection, path_id: str, now: datetime) -> Estimates:
    rows = conn.execute(INPUTS_SQL, (path_id, json.dumps(ESTIMATE_CONTEXTS))).fetchall()
    since = now - timedelta(days=ESTIMATE_DAYS)
    by_type: defaultdict[str, list[float]] = defaultdict(list)
    first: dict[str, float] = {}
    for row in rows:
        first.setdefault(row["item_id"], row["seconds"])
        if datetime.fromisoformat(row["started_at"]) >= since:
            by_type[_type_name(row)].append(row["seconds"])
    recalls = [
        row[0] / SECONDS_PER_MINUTE
        for row in conn.execute(RECALLS_SQL, (path_id, RECALL_SAMPLES))
    ]
    return estimate_tasks(dict(by_type), recalls, [], list(first.values()))


def _first_target_day(conn: sqlite3.Connection, path_id: str) -> date | None:
    row = conn.execute(
        "SELECT MIN(valid_from) FROM time_target WHERE path_id = ?", (path_id,)
    ).fetchone()
    return date.fromisoformat(row[0]) if row and row[0] else None


def _time_rows(
    conn: sqlite3.Connection, path_id: str, now: datetime
) -> tuple[dict[date, int], list[float]]:
    today = now.date()
    first = _first_target_day(conn, path_id)
    start = (
        max(today - timedelta(days=PAST_DAYS), first)
        if first and first < today
        else today
    )
    end = today + timedelta(days=HORIZON_DAYS - 1)
    rows = tracker.details(
        conn, path_id, start, end, tracker.idle_seconds(conn), now.tzinfo or UTC
    )
    targets = {row.day: row.target_minutes for row in rows}
    actual = [row.actual_minutes for row in rows if row.day < today]
    return targets, actual


def load_inputs(conn: sqlite3.Connection, path_id: str, now: datetime) -> PlanInputs:
    path = conn.execute(
        "SELECT deadline, desired_retention FROM path WHERE id = ?", (path_id,)
    ).fetchone()
    rows = conn.execute(ITEMS_SQL, (path_id,)).fetchall()
    new_items = [
        NewItem(row["id"], row["unit_id"], _type_name(row))
        for row in rows
        if not row["scheduled"]
    ]
    targets, actual = _time_rows(conn, path_id, now)
    learner = path["desired_retention"]
    parameters, _source = params.current_parameters(conn)
    return PlanInputs(
        today=now.date(),
        targets=targets,
        actual_minutes_14d=actual,
        items=_item_cards(rows, now),
        units=_unit_cards(conn, path_id, now),
        new_units=_new_units(conn, path_id, new_items),
        new_items=new_items,
        deadline=date.fromisoformat(path["deadline"]) if path["deadline"] else None,
        retention_set_by_learner=None if learner == DEFAULT_RETENTION else learner,
        estimates=_estimates(conn, path_id, now),
        parameters=tuple(parameters),
    )


def _deadline(inputs: PlanInputs, retention: float) -> DeadlineInfo | None:
    if inputs.deadline is None:
        return None
    need = need_minutes(inputs, inputs.estimates, retention, inputs.today)
    actual = mean(inputs.actual_minutes_14d) if inputs.actual_minutes_14d else 0.0
    return deadline_info(inputs.deadline, need, actual)


def _store(
    conn: sqlite3.Connection, path_id: str, now: datetime, days: list[PlanDay]
) -> None:
    rows = [
        (
            path_id,
            now.isoformat(),
            day.day.isoformat(),
            ordinal,
            task.task_kind.value,
            task.ref_id,
            task.minutes,
            json.dumps(task.reason, ensure_ascii=False),
        )
        for day in days
        for ordinal, task in enumerate(day.tasks)
    ]
    conn.execute("BEGIN IMMEDIATE")
    conn.execute("DELETE FROM plan_day WHERE path_id = ?", (path_id,))
    conn.executemany(PLAN_INSERT_SQL, rows)


def build_roadmap(
    conn: sqlite3.Connection, path_id: str, now: datetime, min_reviews: int
) -> Roadmap:
    inputs = load_inputs(conn, path_id, now)
    available = available_minutes(
        inputs.targets, inputs.actual_minutes_14d, inputs.today
    )
    choice = choose_retention(
        inputs,
        available,
        new_work_minutes_per_day(inputs, inputs.estimates, inputs.today),
    )
    rate = new_work_per_day(inputs, available, choice.retention)
    days = fill_days(inputs, available, choice.retention, rate)
    note = param_note(params.review_count(conn), min_reviews, optimizer_available())
    _store(conn, path_id, now, days)
    return Roadmap(
        choice.retention,
        choice.extra_minutes_next_retention,
        days,
        _deadline(inputs, choice.retention),
        note,
    )
