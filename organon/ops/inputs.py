from pydantic import AwareDatetime, BaseModel, Field

from organon.api.registry import OpContext, operation
from organon.corpus.unit_store import live_unit
from organon.engine.recorder import WrittenKind, record_written
from organon.errors import ErrorCode, NotFound
from organon.plugins.core import require_path
from organon.progress.weak_points import WeakPoint, weak_points
from organon.records.history import HistoryEntry, input_history
from organon.store.paths import path_database

MAX_WRITTEN_CHARS = 50_000
DEFAULT_WEAK_POINTS = 5
MAX_WEAK_POINTS = 100


class SubmitWrittenInput(BaseModel):
    subject_id: str
    unit_id: str
    kind: WrittenKind
    text: str = Field(min_length=1, max_length=MAX_WRITTEN_CHARS)
    started_at: AwareDatetime
    seconds: float = Field(ge=0)
    session_id: str | None = None


class SubmitWrittenOut(BaseModel):
    input_id: str
    at: str


class InputHistoryInput(BaseModel):
    subject_id: str
    item_id: str | None = None
    unit_id: str | None = None


class InputHistoryOut(BaseModel):
    inputs: list[HistoryEntry]


class WeakPointsInput(BaseModel):
    subject_id: str
    path_id: str
    unit_id: str | None = None
    limit: int = Field(default=DEFAULT_WEAK_POINTS, ge=1, le=MAX_WEAK_POINTS)


class WeakPointsOut(BaseModel):
    items: list[WeakPoint]


@operation("submit_written", who={"web"}, writes=True)
def submit_written(body: SubmitWrittenInput, context: OpContext) -> SubmitWrittenOut:
    with path_database(context.settings.home, body.subject_id) as conn:
        live_unit(conn, body.unit_id)
        if body.session_id is not None and conn.execute(
            "SELECT 1 FROM session WHERE id = ?", (body.session_id,)
        ).fetchone() is None:
            raise NotFound(ErrorCode.UNKNOWN_SESSION, f"no session {body.session_id}", "session_id")
        input_id = record_written(
            conn, body.unit_id, body.kind, body.text, body.started_at, body.seconds, body.session_id
        )
    return SubmitWrittenOut(input_id=input_id, at=body.started_at.isoformat())


@operation("get_input_history", who={"agent", "web"}, writes=False)
def get_input_history(body: InputHistoryInput, context: OpContext) -> InputHistoryOut:
    with path_database(context.settings.home, body.subject_id) as conn:
        return InputHistoryOut(inputs=input_history(conn, body.subject_id, body.item_id, body.unit_id))


@operation("get_weak_points", who={"agent", "web"}, writes=False)
def get_weak_points(body: WeakPointsInput, context: OpContext) -> WeakPointsOut:
    with path_database(context.settings.home, body.subject_id) as conn:
        require_path(conn, body.path_id)
        return WeakPointsOut(items=weak_points(conn, body.path_id, body.unit_id, body.limit))
