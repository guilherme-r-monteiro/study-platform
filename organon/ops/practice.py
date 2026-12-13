import json
import sqlite3
from datetime import datetime

from pydantic import BaseModel

from organon.api.registry import OpContext, operation
from organon.engine.recorder import InputContext
from organon.engine.session_builder import Device
from organon.errors import ErrorCode, Invalid, NotFound
from organon.items.flag_filter import not_flagged
from organon.ops.study import OpenItemInput, SessionItem, open_item
from organon.plugins.core import require_path
from organon.store.paths import path_database

PRACTICE_TASK_TYPE_ID = "practice-task"
ACTIVE_STATUS = "active"


class SubjectPathInput(BaseModel):
    subject_id: str
    path_id: str


class StartPracticeInput(SubjectPathInput):
    item_id: str
    device: Device = "computer"


class MetricSeriesInput(BaseModel):
    subject_id: str
    item_id: str


class MetricSpecOut(BaseModel):
    name: str
    label: str
    unit: str
    target: float
    direction: str


class PracticeTaskOut(BaseModel):
    item_id: str
    unit_id: str
    title: str
    minutes: int
    metrics: list[MetricSpecOut]
    last_at: datetime | None


class ListPracticeTasksOutput(BaseModel):
    tasks: list[PracticeTaskOut]


class StartPracticeOutput(BaseModel):
    session_id: str
    item: SessionItem


class MetricPoint(BaseModel):
    at: datetime
    session_id: str | None
    input_id: str
    value: float


class MetricSeries(MetricSpecOut):
    points: list[MetricPoint]


class MetricSeriesOutput(BaseModel):
    metrics: list[MetricSeries]


def _metric_specs(item: sqlite3.Row) -> list[MetricSpecOut]:
    return [MetricSpecOut.model_validate(spec) for spec in json.loads(item["body_json"])["metrics"]]


def _title(item: sqlite3.Row) -> str:
    lines = (line.strip() for line in json.loads(item["body_json"])["instructions"].splitlines())
    return next((line for line in lines if line), "")


def _last_times(conn: sqlite3.Connection, item_ids: list[str]) -> dict[str, datetime]:
    rows = conn.execute(
        "SELECT item_id, started_at FROM input WHERE context = ? AND item_id IN (SELECT value FROM json_each(?))",
        (InputContext.PRACTICE, json.dumps(item_ids)),
    ).fetchall()
    last: dict[str, datetime] = {}
    for row in rows:
        started = datetime.fromisoformat(row["started_at"])
        if row["item_id"] not in last or started > last[row["item_id"]]:
            last[row["item_id"]] = started
    return last


def _practice_items(conn: sqlite3.Connection, path_id: str) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT * FROM item WHERE path_id = ? AND type_id = ? AND status = ? AND " + not_flagged("item.id") + " ORDER BY rowid",
        (path_id, PRACTICE_TASK_TYPE_ID, ACTIVE_STATUS),
    ).fetchall()


def _practice_item(conn: sqlite3.Connection, item_id: str) -> sqlite3.Row:
    item = conn.execute("SELECT * FROM item WHERE id = ?", (item_id,)).fetchone()
    if item is None:
        raise NotFound(ErrorCode.UNKNOWN_ITEM, f"no item {item_id}", "item_id")
    if item["type_id"] != PRACTICE_TASK_TYPE_ID:
        raise Invalid(ErrorCode.SCHEMA_VIOLATION, f"item {item_id} is not a practice task", "item_id")
    return item


@operation("list_practice_tasks", who={"agent", "web"}, writes=False)
def list_practice_tasks(body: SubjectPathInput, context: OpContext) -> ListPracticeTasksOutput:
    with path_database(context.settings.home, body.subject_id) as conn:
        require_path(conn, body.path_id)
        items = _practice_items(conn, body.path_id)
        last = _last_times(conn, [item["id"] for item in items])
    return ListPracticeTasksOutput(
        tasks=[
            PracticeTaskOut(
                item_id=item["id"],
                unit_id=item["unit_id"],
                title=_title(item),
                minutes=json.loads(item["body_json"])["minutes"],
                metrics=_metric_specs(item),
                last_at=last.get(item["id"]),
            )
            for item in items
        ]
    )


@operation("start_practice", who={"web"}, writes=True)
def start_practice(body: StartPracticeInput, context: OpContext) -> StartPracticeOutput:
    with path_database(context.settings.home, body.subject_id) as conn:
        require_path(conn, body.path_id)
        item = _practice_item(conn, body.item_id)
        if item["path_id"] != body.path_id:
            raise NotFound(ErrorCode.UNKNOWN_ITEM, f"no item {body.item_id} in path {body.path_id}", "item_id")
    opened = open_item(
        OpenItemInput(subject_id=body.subject_id, item_id=body.item_id, context="practice", device=body.device), context
    )
    return StartPracticeOutput(session_id=opened.session_id, item=opened.item)


@operation("get_metric_series", who={"agent", "web"}, writes=False)
def get_metric_series(body: MetricSeriesInput, context: OpContext) -> MetricSeriesOutput:
    with path_database(context.settings.home, body.subject_id) as conn:
        item = _practice_item(conn, body.item_id)
        rows = conn.execute(
            "SELECT m.metric, m.value, i.id AS input_id, i.session_id, i.started_at FROM metric_value m"
            " JOIN input i ON i.id = m.input_id WHERE i.item_id = ?",
            (body.item_id,),
        ).fetchall()
    points = [(row["metric"], MetricPoint(at=row["started_at"], session_id=row["session_id"], input_id=row["input_id"], value=row["value"])) for row in rows]
    return MetricSeriesOutput(
        metrics=[
            MetricSeries(**spec.model_dump(), points=sorted((point for name, point in points if name == spec.name), key=lambda point: (point.at, point.input_id)))
            for spec in _metric_specs(item)
        ]
    )
