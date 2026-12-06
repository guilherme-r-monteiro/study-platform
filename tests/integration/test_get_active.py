from fastapi.testclient import TestClient

from organon.api.app import create_app
from organon.settings import Settings
from organon.store.registry_file import RegistryFile


def _client(settings: Settings) -> TestClient:
    return TestClient(create_app(settings))


def test_no_subject_gives_nulls(settings: Settings) -> None:
    response = _client(settings).post("/api/v1/get_active", json={})
    assert response.status_code == 200
    assert response.json() == {"subject_id": None, "path_id": None}


def test_first_subject_without_active_path(settings: Settings) -> None:
    client = _client(settings)
    first = client.post("/api/v1/create_subject", json={"title": "Spanish", "language": "es"}).json()["subject_id"]
    client.post("/api/v1/create_subject", json={"title": "Physics", "language": "en"})
    assert client.post("/api/v1/get_active", json={}).json() == {"subject_id": first, "path_id": None}


def test_active_path_wins(settings: Settings) -> None:
    client = _client(settings)
    client.post("/api/v1/create_subject", json={"title": "Spanish", "language": "es"})
    second = client.post("/api/v1/create_subject", json={"title": "Physics", "language": "en"}).json()["subject_id"]
    RegistryFile(settings.home).set_active(second, "main")
    assert client.post("/api/v1/get_active", json={}).json() == {"subject_id": second, "path_id": "main"}
