from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from pydantic import BaseModel, Field

from organon.api.app import create_app
from organon.api.error_shape import field_path
from organon.api.registry import OPERATIONS, operation
from organon.errors import ErrorCode, NotFound
from organon.settings import Settings


class Citation(BaseModel):
    quote: str = Field(min_length=3)


class Entry(BaseModel):
    citations: list[Citation]


class ShapeInput(BaseModel):
    title: str
    language: str = Field(min_length=2)
    items: list[Entry] = []


class ShapeOutput(BaseModel):
    ok: bool


@pytest.fixture
def client(settings: Settings) -> Iterator[TestClient]:
    @operation("shape_check", who={"agent"}, writes=False)
    def shape_check(body: ShapeInput) -> ShapeOutput:
        return ShapeOutput(ok=True)

    @operation("missing_job", who={"agent"}, writes=False)
    def missing_job(body: ShapeOutput) -> ShapeOutput:
        raise NotFound(code=ErrorCode.UNKNOWN_JOB, message="no job j-000000000000")

    yield TestClient(create_app(settings))
    OPERATIONS.pop("shape_check")
    OPERATIONS.pop("missing_job")


def test_each_field_error_is_listed(client: TestClient) -> None:
    response = client.post("/api/v1/shape_check", json={"language": "e"})
    assert response.status_code == 422
    errors = response.json()["errors"]
    assert sorted(error["field"] for error in errors) == ["language", "title"]
    assert all(error["code"] and error["message"] for error in errors)


def test_nested_field_path_uses_dots_and_indexes(client: TestClient) -> None:
    body = {"title": "t", "language": "es", "items": [{"citations": [{"quote": "ok!"}, {"quote": "x"}]}]}
    errors = client.post("/api/v1/shape_check", json=body).json()["errors"]
    assert [error["field"] for error in errors] == ["items[0].citations[1].quote"]
    assert field_path(("body", "items", 3, "citations", 0, "quote")) == "items[3].citations[0].quote"


def test_domain_error_uses_same_shape(client: TestClient) -> None:
    response = client.post("/api/v1/missing_job", json={"ok": True})
    assert response.status_code == 404
    assert response.json() == {"errors": [{"field": None, "code": "unknown_job", "message": "no job j-000000000000"}]}
