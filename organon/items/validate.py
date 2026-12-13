import sqlite3
from dataclasses import dataclass
from pathlib import Path

from jsonschema import Draft202012Validator
from pydantic import BaseModel, Field, JsonValue

from organon.api.error_shape import field_path
from organon.corpus.citations import CitationIn, citation_error
from organon.corpus.unit_store import live_unit
from organon.items.code_exercise import CODE_EXERCISE_TYPE, code_exercise_problems
from organon.errors import STATUS_INVALID, STATUS_NOT_FOUND, ErrorCode, ErrorEntry, NotFound
from organon.items import media as item_media
from organon.items.rubric import RUBRIC_RECIPE, rubric_problems
from organon.items.structured_rules import structured_problems
from organon.items.variants import Template, TemplateError, make_params, render_variant
from organon.plugins.catalog import ItemTypeInfo, item_types_for_path

MAX_CITATIONS = 20
SCHEMA_ROOT = "body"
SCHEMA_CHECKED_FIELDS = ("body", "answer")
CHOICE_TYPE = "choice@1"
CHECK_SEED = "check"
TEMPLATE_FIELD = "template"


class ItemIn(BaseModel):
    type: str
    unit_id: str
    body: dict[str, JsonValue]
    answer: dict[str, JsonValue]
    rubric: dict[str, JsonValue] | None = None
    media: list[JsonValue] = Field(default=[], max_length=item_media.MAX_MEDIA)
    template: Template | None = None
    citations: list[CitationIn] = Field(min_length=1, max_length=MAX_CITATIONS)


@dataclass(frozen=True)
class FieldError(ErrorEntry):
    status: int = STATUS_INVALID


def _unit_error(
    conn: sqlite3.Connection, path_id: str, unit: sqlite3.Row | None, unit_id: str, field: str
) -> FieldError | None:
    if unit is None:
        return FieldError(field, ErrorCode.UNKNOWN_UNIT, f"no unit {unit_id}", STATUS_NOT_FOUND)
    if not unit["is_leaf"]:
        return FieldError(field, ErrorCode.NOT_LEAF_UNIT, f"unit {unit_id} is not a leaf unit")
    in_path = conn.execute(
        "SELECT 1 FROM path_unit u JOIN path p ON p.id = u.path_id AND p.current_version = u.version"
        " WHERE p.id = ? AND u.unit_id = ?",
        (path_id, unit_id),
    ).fetchone()
    if in_path is None:
        return FieldError(field, ErrorCode.UNIT_NOT_IN_PATH, f"unit {unit_id} is not in path {path_id}")
    return None


def _find_unit(conn: sqlite3.Connection, unit_id: str) -> sqlite3.Row | None:
    try:
        return live_unit(conn, unit_id)
    except NotFound:
        return None


def _schema_errors(item: ItemIn, item_type: ItemTypeInfo, prefix: str) -> list[FieldError]:
    errors: list[FieldError] = []
    for name in SCHEMA_CHECKED_FIELDS:
        validator = Draft202012Validator(getattr(item_type.schemas, name))
        for error in validator.iter_errors(getattr(item, name)):
            inner = field_path((SCHEMA_ROOT, *error.absolute_path))
            separator = "" if not inner or inner.startswith("[") else "."
            errors.append(FieldError(f"{prefix}{name}{separator}{inner}", ErrorCode.SCHEMA_VIOLATION, error.message))
    return errors


def _checked_variant(item: ItemIn) -> ItemIn:
    params = make_params(item.template.model_dump(), CHECK_SEED)
    return item.model_copy(
        update={"body": render_variant(item.body, params), "answer": render_variant(item.answer, params)}
    )


def _template_errors(item: ItemIn, item_type: ItemTypeInfo, prefix: str) -> list[FieldError]:
    try:
        rendered = _checked_variant(item)
    except TemplateError as error:
        return [FieldError(f"{prefix}{TEMPLATE_FIELD}", ErrorCode.SCHEMA_VIOLATION, str(error))]
    errors = _typed_errors(rendered, item_type, prefix)
    return [FieldError(f"{prefix}{TEMPLATE_FIELD}", error.code, f"{error.field}: {error.message}") for error in errors]


def _typed_errors(item: ItemIn, item_type: ItemTypeInfo, prefix: str) -> list[FieldError]:
    errors = _schema_errors(item, item_type, prefix)
    if item.type == CHOICE_TYPE and not errors:
        errors = _missing_options(item, prefix)
    if item.type == CODE_EXERCISE_TYPE and not errors:
        errors = _code_exercise_errors(item, prefix)
    return errors


def _missing_options(item: ItemIn, prefix: str) -> list[FieldError]:
    option_count = len(item.body["options"])
    return [
        FieldError(f"{prefix}answer.correct[{index}]", ErrorCode.SCHEMA_VIOLATION, f"there is no option {option}")
        for index, option in enumerate(item.answer["correct"])
        if option >= option_count
    ]


def _code_exercise_errors(item: ItemIn, prefix: str) -> list[FieldError]:
    return [
        FieldError(f"{prefix}{field}", ErrorCode.SCHEMA_VIOLATION, message)
        for field, message in code_exercise_problems(item.body, item.answer)
    ]


def _outside_source(conn: sqlite3.Connection, passage_id: str, source_id: str) -> bool:
    row = conn.execute(
        "SELECT u.source_id FROM passage p JOIN unit u ON u.id = p.unit_id WHERE p.id = ?", (passage_id,)
    ).fetchone()
    return row is not None and row["source_id"] != source_id


def _citation_errors(
    conn: sqlite3.Connection, item: ItemIn, unit: sqlite3.Row | None, prefix: str
) -> list[FieldError]:
    errors: list[FieldError] = []
    for index, citation in enumerate(item.citations):
        field = f"{prefix}citations[{index}]"
        if unit is not None and _outside_source(conn, citation.passage_id, unit["source_id"]):
            message = f"passage {citation.passage_id} is not in the source of unit {item.unit_id}"
            errors.append(FieldError(f"{field}.passage_id", ErrorCode.UNKNOWN_PASSAGE, message))
        elif error := citation_error(conn, citation, field):
            errors.append(FieldError(error.field, error.code, error.message))
    return errors


def _structured_errors(
    item: ItemIn, types: dict[str, ItemTypeInfo], files_root: Path | None, prefix: str
) -> list[FieldError]:
    problems = structured_problems(item.type, item.body, item.answer, types.keys(), files_root)
    return [FieldError(f"{prefix}{field}", code, message) for field, code, message in problems]


def _rubric_errors(item: ItemIn, item_type: ItemTypeInfo, prefix: str) -> list[FieldError]:
    needed = item_type.grade.get("recipe") == RUBRIC_RECIPE
    return [FieldError(f"{prefix}{field}", ErrorCode.SCHEMA_VIOLATION, message) for field, message in rubric_problems(item.rubric, needed)]


def _media_errors(conn: sqlite3.Connection, item: ItemIn, prefix: str) -> list[FieldError]:
    return [
        FieldError(f"{prefix}media[{problem.index}]", problem.code, problem.message)
        for problem in item_media.media_problems(conn, item.media)
    ]


def check_item(
    conn: sqlite3.Connection,
    path_id: str,
    item: ItemIn,
    types: dict[str, ItemTypeInfo],
    prefix: str,
    files_root: Path | None = None,
) -> list[FieldError]:
    errors: list[FieldError] = []
    item_type = types.get(item.type)
    if item_type is None:
        message = f"item type {item.type} is not enabled for path {path_id}"
        errors.append(FieldError(f"{prefix}type", ErrorCode.ITEM_TYPE_NOT_ENABLED, message))
    unit = _find_unit(conn, item.unit_id)
    if failed := _unit_error(conn, path_id, unit, item.unit_id, f"{prefix}unit_id"):
        errors.append(failed)
    if item_type is not None:
        if item.template is None:
            schema_errors = _typed_errors(item, item_type, prefix)
            if not schema_errors:
                schema_errors = _structured_errors(item, types, files_root, prefix)
        else:
            schema_errors = _template_errors(item, item_type, prefix)
        errors += schema_errors + _rubric_errors(item, item_type, prefix)
    return errors + _media_errors(conn, item, prefix) + _citation_errors(conn, item, unit, prefix)


def enabled_types(conn: sqlite3.Connection, path_id: str, home: Path | None) -> dict[str, ItemTypeInfo]:
    return {info.type: info for info in item_types_for_path(conn, path_id, home)}


def validate_items(
    conn: sqlite3.Connection, path_id: str, items: list[ItemIn], home: Path | None = None, files_root: Path | None = None
) -> list[FieldError]:
    types = enabled_types(conn, path_id, home)
    return [
        error
        for index, item in enumerate(items)
        for error in check_item(conn, path_id, item, types, f"items[{index}].", files_root)
    ]
