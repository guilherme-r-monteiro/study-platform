import sqlite3

from jsonschema import Draft202012Validator

from organon.paths.validate import load_schema, validate
from tests.unit.paths.conftest import fixture_document


def test_schema_is_valid_2020_12() -> None:
    schema = load_schema(1)
    Draft202012Validator.check_schema(schema)
    assert schema["$id"] == "https://organon.local/schemas/path-v1.json"


def test_valid_fixture_passes(conn: sqlite3.Connection) -> None:
    assert validate(fixture_document("valid-v1.json"), conn, path_exists=False) == []
