import threading
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from organon.api.app import create_app
from organon.settings import Settings
from tests.integration.legacy_stub import INFO, serve
from tests.integration.ports import free_port


@pytest.fixture
def legacy_port() -> Iterator[int]:
    port = free_port()
    server = serve(port)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield port
    server.shutdown()
    server.server_close()
    thread.join()


def test_forwards_get_and_post(settings: Settings, legacy_port: int) -> None:
    with TestClient(create_app(settings.model_copy(update={"legacy_port": legacy_port}))) as client:
        assert client.get("/legacy/api/info").json() == INFO
        posted = client.post("/legacy/api/echo?x=1", json={"a": 1}).json()
        assert posted == {"echo": {"a": 1}, "content_type": "application/json"}
        assert client.get("/api/v1/health").json() == {"status": "ok", "legacy": True}


def test_unavailable_gives_typed_error(settings: Settings) -> None:
    with TestClient(create_app(settings.model_copy(update={"legacy_port": free_port()}))) as client:
        response = client.get("/legacy/api/info")
    assert response.status_code == 502
    assert response.json()["errors"][0]["code"] == "legacy_unavailable"


def test_no_route_without_legacy_port(settings: Settings) -> None:
    with TestClient(create_app(settings)) as client:
        assert client.get("/legacy/x").status_code == 404
        assert client.get("/api/v1/health").json()["legacy"] is False
