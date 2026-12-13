from pathlib import Path

from fastapi.testclient import TestClient

from organon.api.app import create_app
from organon.settings import Settings


def test_create_and_list_subject_makes_folders(settings: Settings) -> None:
    client = TestClient(create_app(settings))
    response = client.post("/api/v1/create_subject", json={"title": "Spanish", "language": "es"})
    assert response.status_code == 200
    subject_id = response.json()["subject_id"]
    folder: Path = settings.home / "subjects" / subject_id
    assert (folder / "subject.sqlite").is_file()
    for name in ("backups", "files/raw", "files/figures", "files/inputs", "files/speech"):
        assert (folder / name).is_dir()
    assert list((folder / "backups").glob("*-before-0001.sqlite"))
    assert (settings.home / "registry.json").is_file()
    listed = client.post("/api/v1/list_subjects", json={}).json()
    assert listed == {"subjects": [{"subject_id": subject_id, "title": "Spanish", "language": "es", "paths": []}]}


def test_health_and_unknown_job(settings: Settings) -> None:
    client = TestClient(create_app(settings))
    assert client.get("/api/v1/health").json() == {"status": "ok", "legacy": False}
    response = client.post("/api/v1/get_job", json={"job_id": "j-000000000000"})
    assert response.status_code == 404
    assert response.json()["errors"][0]["code"] == "unknown_job"


def test_unknown_route_is_404(settings: Settings) -> None:
    client = TestClient(create_app(settings))
    assert client.post("/api/v1/no_such_operation", json={}).status_code == 404


def test_openapi_lists_operations_with_schemas(settings: Settings) -> None:
    spec = TestClient(create_app(settings)).get("/api/v1/openapi.json").json()
    for name in ("create_subject", "list_subjects", "get_job"):
        post = spec["paths"][f"/api/v1/{name}"]["post"]
        assert post["operationId"] == name
        assert post["requestBody"]["content"]["application/json"]["schema"]
        assert post["responses"]["200"]["content"]["application/json"]["schema"]


def test_run_jobs_test_operation(test_settings: Settings) -> None:
    client = TestClient(create_app(test_settings))
    assert client.post("/api/v1/_test/run_jobs", json={}).json() == {"ran": 0}
    reset = client.post("/api/v1/_test/clock_reset", json={}).json()
    assert reset["now"]


def test_static_page_is_served(settings: Settings) -> None:
    response = TestClient(create_app(settings)).get("/")
    assert response.status_code == 200
    assert "<title>Organon</title>" in response.text


def test_server_binds_loopback_only(settings: Settings) -> None:
    assert settings.host == "127.0.0.1"
