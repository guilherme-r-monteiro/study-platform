import json
import sqlite3
from enum import StrEnum

from pydantic import BaseModel

from organon.api.registry import OpContext, operation
from organon.errors import ErrorCode, Invalid, NotFound
from organon.items.code_exercise import CODE_EXERCISE_TYPE, CodeAnswer, CodeLimits, CodeTest, visible_tests
from organon.items.validate import enabled_types
from organon.store.paths import path_database

SCOPE_FIELD = "scope"
ITEM_FIELD = "item_id"


class ItemTestsScope(StrEnum):
    VISIBLE = "visible"
    ALL = "all"


class GetItemTestsInput(BaseModel):
    subject_id: str
    item_id: str
    scope: ItemTestsScope
    session_id: str | None


class ItemTests(BaseModel):
    tests: list[CodeTest]
    limits: CodeLimits


def _require_code_item(conn: sqlite3.Connection, body: GetItemTestsInput, context: OpContext) -> sqlite3.Row:
    item = conn.execute("SELECT * FROM item WHERE id = ?", (body.item_id,)).fetchone()
    if item is None:
        raise NotFound(ErrorCode.UNKNOWN_ITEM, f"no item {body.item_id}", ITEM_FIELD)
    types = enabled_types(conn, item["path_id"], context.settings.home)
    if f"{item['type_id']}@{item['type_major']}" != CODE_EXERCISE_TYPE or CODE_EXERCISE_TYPE not in types:
        message = f"item {body.item_id} is not a {CODE_EXERCISE_TYPE} item enabled for its path"
        raise Invalid(ErrorCode.ITEM_TYPE_NOT_ENABLED, message, ITEM_FIELD)
    return item


def _session_holds_item(conn: sqlite3.Connection, session_id: str | None, item_id: str) -> bool:
    if session_id is None:
        return False
    session = conn.execute("SELECT queue_json, ended_at FROM session WHERE id = ?", (session_id,)).fetchone()
    if session is None or session["ended_at"] is not None:
        return False
    return any(entry.get("item_id") == item_id for entry in json.loads(session["queue_json"]))


def _require_open_session(conn: sqlite3.Connection, body: GetItemTestsInput) -> None:
    if not _session_holds_item(conn, body.session_id, body.item_id):
        message = "all tests need an open session that holds the item"
        raise Invalid(ErrorCode.SCHEMA_VIOLATION, message, SCOPE_FIELD)


@operation("get_item_tests", who={"web"}, writes=False)
def get_item_tests(body: GetItemTestsInput, context: OpContext) -> ItemTests:
    with path_database(context.settings.home, body.subject_id) as conn:
        item = _require_code_item(conn, body, context)
        if body.scope == ItemTestsScope.ALL:
            _require_open_session(conn, body)
        answer = CodeAnswer.model_validate(json.loads(item["answer_json"]))
        tests = answer.tests if body.scope == ItemTestsScope.ALL else visible_tests(answer.tests)
        return ItemTests(tests=tests, limits=answer.limits)
