import sqlite3
from typing import Any

import pytest

from organon.paths.validate import validate
from tests.unit.paths.conftest import fixture_document


def _pointers(document: dict[str, Any], conn: sqlite3.Connection, path_exists: bool = False) -> list[tuple[str | None, str]]:
    return sorted((error.field or "", error.code) for error in validate(document, conn, path_exists))


def _group(group_id: str, member_kind: str, members: list[str]) -> dict[str, Any]:
    return {"group_id": group_id, "kind": "confusable", "member_kind": member_kind, "members": members}


def test_every_error_has_its_pointer(conn: sqlite3.Connection) -> None:
    errors = validate(fixture_document("invalid-v1.json"), conn, path_exists=False)
    assert sorted((error.field, error.code) for error in errors) == [
        ("", "schema_violation"),
        ("/desired_retention", "schema_violation"),
        ("/units/1", "unknown_unit"),
        ("/units/2", "not_leaf_unit"),
    ]
    assert all(error.message for error in errors)


def test_group_member_not_in_units(conn: sqlite3.Connection) -> None:
    document = fixture_document("valid-v1.json") | {"groups": [_group("g", "unit", ["u-a", "u-c"])]}
    assert _pointers(document, conn) == [("/groups/0/members/1", "unknown_unit")]


def test_group_ids_are_unique(conn: sqlite3.Connection) -> None:
    group = _group("g", "unit", ["u-a", "u-b"])
    document = fixture_document("valid-v1.json") | {"groups": [group, group]}
    assert _pointers(document, conn) == [("/groups/1/group_id", "schema_violation")]


def test_item_members_are_checked_only_for_an_existing_path(conn: sqlite3.Connection) -> None:
    document = fixture_document("valid-v1.json") | {"groups": [_group("g", "item", ["i-1", "i-2"])]}
    assert _pointers(document, conn) == []
    assert _pointers(document, conn, path_exists=True) == [
        ("/groups/0/members/0", "unknown_item"),
        ("/groups/0/members/1", "unknown_item"),
    ]


@pytest.mark.parametrize(
    "changes",
    [{"units": "u-a", "groups": []}, {"units": [{"id": "u-a"}], "groups": []}, {"groups": "g"}, {"groups": [1]}, {"groups": [{"members": 1}]}, {"id": 5}],
)
def test_wrong_types_give_schema_errors_only(conn: sqlite3.Connection, changes: dict[str, Any]) -> None:
    errors = validate(fixture_document("valid-v1.json") | changes, conn, path_exists=True)
    assert errors
    assert {error.code for error in errors} == {"schema_violation"}


def test_bad_date_is_a_schema_error(conn: sqlite3.Connection) -> None:
    document = fixture_document("valid-v1.json") | {"deadline": "2027-02-30"}
    assert _pointers(document, conn) == [("/deadline", "schema_violation")]


@pytest.mark.parametrize(
    ("changes", "pointer"),
    [({"id": "abc\n"}, "/id"), ({"voice": {"voice": "v", "language": "es\n"}}, "/voice/language")],
)
def test_trailing_newline_is_a_schema_error(conn: sqlite3.Connection, changes: dict[str, Any], pointer: str) -> None:
    document = fixture_document("valid-v1.json") | changes
    assert _pointers(document, conn) == [(pointer, "schema_violation")]
