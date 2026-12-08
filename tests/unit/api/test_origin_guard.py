from fastapi.testclient import TestClient

from organon.api.app import create_app
from organon.settings import Settings


def test_null_origin_is_403(settings: Settings) -> None:
    response = TestClient(create_app(settings)).post("/api/v1/list_subjects", json={}, headers={"Origin": "null"})
    assert response.status_code == 403
    assert response.json()["errors"][0]["code"] == "origin_not_allowed"
    assert response.json()["errors"][0]["field"] is None


def test_same_origin_passes(settings: Settings) -> None:
    origin = f"http://127.0.0.1:{settings.port}"
    response = TestClient(create_app(settings)).post("/api/v1/list_subjects", json={}, headers={"Origin": origin})
    assert response.status_code == 200
