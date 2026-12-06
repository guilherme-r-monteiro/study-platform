from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from pydantic import BaseModel

from organon.api.app import create_app
from organon.api.registry import OPERATIONS, operation
from organon.settings import Settings


class DummyInput(BaseModel):
    value: int


class DummyOutput(BaseModel):
    doubled: int


@pytest.fixture
def dummy() -> Iterator[None]:
    @operation("dummy", who={"agent"}, writes=False)
    def dummy_op(body: DummyInput) -> DummyOutput:
        return DummyOutput(doubled=body.value * 2)

    yield
    OPERATIONS.pop("dummy")


def test_each_operation_gets_one_route_and_operation_id(dummy: None, settings: Settings) -> None:
    client = TestClient(create_app(settings))
    spec = client.get("/api/v1/openapi.json").json()
    assert spec["openapi"].startswith("3.1")
    assert spec["paths"]["/api/v1/dummy"]["post"]["operationId"] == "dummy"
    assert list(spec["paths"]["/api/v1/dummy"]) == ["post"]
    assert client.post("/api/v1/dummy", json={"value": 4}).json() == {"doubled": 8}


def test_test_operations_absent_without_test_mode(settings: Settings) -> None:
    client = TestClient(create_app(settings))
    assert client.post("/api/v1/_test/clock", json={"now": "2026-12-07T08:00:00-03:00"}).status_code == 404
    paths = client.get("/api/v1/openapi.json").json()["paths"]
    assert not [path for path in paths if path.startswith("/api/v1/_test")]


def test_test_operations_present_in_test_mode_but_not_described(test_settings: Settings) -> None:
    client = TestClient(create_app(test_settings))
    response = client.post("/api/v1/_test/clock", json={"now": "2026-12-07T08:00:00-03:00"})
    assert response.json() == {"now": "2026-12-07T08:00:00-03:00"}
    paths = client.get("/api/v1/openapi.json").json()["paths"]
    assert not [path for path in paths if path.startswith("/api/v1/_test")]
