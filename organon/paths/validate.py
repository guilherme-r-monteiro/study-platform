import json
import sqlite3
from collections.abc import Iterator, Sequence
from enum import StrEnum
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker
from pydantic import JsonValue

from organon.errors import ErrorCode, ErrorEntry, NotFound

SCHEMA_DIR = Path(__file__).parent / "schemas"
SCHEMA_VERSIONS = (1,)
CURRENT_SCHEMA_VERSION = 1

PathError = ErrorEntry


class MemberKind(StrEnum):
    UNIT = "unit"
    ITEM = "item"


def load_schema(version: int) -> dict[str, JsonValue]:
    if version not in SCHEMA_VERSIONS:
        raise NotFound(ErrorCode.UNKNOWN_SCHEMA_VERSION, f"no path schema version {version}", "version")
    return json.loads((SCHEMA_DIR / f"path-v{version}.schema.json").read_text(encoding="utf-8"))


def _pointer(parts: Sequence[str | int]) -> str:
    return "".join("/" + str(part).replace("~", "~0").replace("/", "~1") for part in parts)


def _schema_errors(document: dict[str, JsonValue]) -> Iterator[PathError]:
    validator = Draft202012Validator(load_schema(CURRENT_SCHEMA_VERSION), format_checker=FormatChecker())
    for error in validator.iter_errors(document):
        yield PathError(_pointer(error.absolute_path), ErrorCode.SCHEMA_VIOLATION, error.message)


def _list(value: JsonValue) -> list[JsonValue]:
    return value if isinstance(value, list) else []


def _unknown_unit(pointer: str, message: str) -> PathError:
    return PathError(pointer, ErrorCode.UNKNOWN_UNIT, message)


def _unit_errors(units: list[JsonValue], conn: sqlite3.Connection) -> Iterator[PathError]:
    for index, unit_id in enumerate(units):
        if not isinstance(unit_id, str):
            continue
        row = conn.execute("SELECT is_leaf FROM unit WHERE id = ? AND retired_at IS NULL", (unit_id,)).fetchone()
        if row is None:
            yield _unknown_unit(f"/units/{index}", f"no unit {unit_id} in this subject")
        elif not row[0]:
            yield PathError(f"/units/{index}", ErrorCode.NOT_LEAF_UNIT, f"unit {unit_id} is not a leaf unit")


def _path_has_item(conn: sqlite3.Connection, path_id: str, item_id: str) -> bool:
    if conn.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'item'").fetchone() is None:
        return False
    row = conn.execute("SELECT 1 FROM item WHERE id = ? AND path_id = ?", (item_id, path_id)).fetchone()
    return row is not None


def _member_errors(
    document: dict[str, JsonValue],
    group: dict[str, JsonValue],
    pointer: str,
    conn: sqlite3.Connection,
    path_exists: bool,
) -> Iterator[PathError]:
    path_id = document.get("id")
    units = _list(document.get("units"))
    for index, member in enumerate(_list(group.get("members"))):
        if not isinstance(member, str):
            continue
        field = f"{pointer}/members/{index}"
        if group.get("member_kind") == MemberKind.UNIT and member not in units:
            yield _unknown_unit(field, f"unit {member} is not in units")
        if group.get("member_kind") == MemberKind.ITEM and path_exists and isinstance(path_id, str):
            if not _path_has_item(conn, path_id, member):
                yield PathError(field, ErrorCode.UNKNOWN_ITEM, f"no item {member} in this path")


def _group_errors(
    document: dict[str, JsonValue], conn: sqlite3.Connection, path_exists: bool
) -> Iterator[PathError]:
    seen: list[str] = []
    for index, group in enumerate(_list(document.get("groups"))):
        if not isinstance(group, dict):
            continue
        pointer = f"/groups/{index}"
        group_id = group.get("group_id")
        if isinstance(group_id, str):
            if group_id in seen:
                message = f"group_id {group_id} is not unique"
                yield PathError(f"{pointer}/group_id", ErrorCode.SCHEMA_VIOLATION, message)
            seen.append(group_id)
        yield from _member_errors(document, group, pointer, conn, path_exists)


def validate(document: dict[str, JsonValue], conn: sqlite3.Connection, path_exists: bool) -> list[PathError]:
    return [
        *_schema_errors(document),
        *_unit_errors(_list(document.get("units")), conn),
        *_group_errors(document, conn, path_exists),
    ]
