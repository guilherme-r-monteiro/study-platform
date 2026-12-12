from pydantic import BaseModel, Field

from organon.api.registry import OpContext, operation
from organon.items import flags
from organon.items.flags import Flag, FlagAction, FlagState
from organon.plugins.core import require_path
from organon.store.paths import path_database

MAX_REASON_CHARS = 2000


class FlagItemInput(BaseModel):
    subject_id: str
    item_id: str
    reason: str = Field(min_length=1, max_length=MAX_REASON_CHARS)


class FlagItemOut(BaseModel):
    flag_id: str


class ListFlagsInput(BaseModel):
    subject_id: str
    path_id: str
    state: FlagState


class ListFlagsOut(BaseModel):
    flags: list[Flag]


class HandleFlagInput(BaseModel):
    subject_id: str
    flag_id: str
    action: FlagAction
    note: str = Field(max_length=MAX_REASON_CHARS)


class HandleFlagOut(BaseModel):
    flag_id: str
    handled_at: str
    action: FlagAction


@operation("flag_item", who={"web"}, writes=True)
def flag_item(body: FlagItemInput, context: OpContext) -> FlagItemOut:
    with path_database(context.settings.home, body.subject_id) as conn:
        return FlagItemOut(flag_id=flags.flag(conn, body.item_id, body.reason))


@operation("list_flags", who={"agent"}, writes=False)
def list_flags(body: ListFlagsInput, context: OpContext) -> ListFlagsOut:
    with path_database(context.settings.home, body.subject_id) as conn:
        require_path(conn, body.path_id)
        return ListFlagsOut(flags=flags.flags_in_state(conn, body.path_id, body.state))


@operation("handle_flag", who={"agent"}, writes=True)
def handle_flag(body: HandleFlagInput, context: OpContext) -> HandleFlagOut:
    with path_database(context.settings.home, body.subject_id) as conn:
        handled = flags.handle(conn, body.flag_id, body.action, body.note)
    return HandleFlagOut(flag_id=handled.flag_id, handled_at=str(handled.handled_at), action=FlagAction(handled.action))
