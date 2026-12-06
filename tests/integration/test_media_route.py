import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from organon.api.app import create_app
from organon.settings import Settings

RANGE_BYTES = 100


@pytest.fixture
def client_and_subject(settings: Settings) -> tuple[TestClient, str]:
    client = TestClient(create_app(settings))
    subject_id = client.post("/api/v1/create_subject", json={"title": "Spanish", "language": "es"}).json()["subject_id"]
    raw = settings.home / "subjects" / subject_id / "files" / "raw"
    (raw / "audio.m4a").write_bytes(os.urandom(1000))
    return client, subject_id


def test_range_request_gives_206(client_and_subject: tuple[TestClient, str], settings: Settings) -> None:
    client, subject_id = client_and_subject
    response = client.get(f"/media/{subject_id}/raw/audio.m4a", headers={"Range": "bytes=0-99"})
    assert response.status_code == 206
    assert len(response.content) == RANGE_BYTES
    assert response.headers["accept-ranges"] == "bytes"
    expected = (settings.home / "subjects" / subject_id / "files" / "raw" / "audio.m4a").read_bytes()[:RANGE_BYTES]
    assert response.content == expected


def test_full_request_gives_200_with_content_type(client_and_subject: tuple[TestClient, str]) -> None:
    client, subject_id = client_and_subject
    response = client.get(f"/media/{subject_id}/raw/audio.m4a")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("audio/")
    assert len(response.content) == 1000


@pytest.mark.parametrize(
    "suffix",
    ["../subject.sqlite", "%2e%2e/subject.sqlite", "raw/../../subject.sqlite", "raw/missing.m4a", "raw", ""],
)
def test_path_outside_files_is_404(client_and_subject: tuple[TestClient, str], suffix: str) -> None:
    client, subject_id = client_and_subject
    assert client.get(f"/media/{subject_id}/{suffix}").status_code == 404


def test_unknown_subject_is_404(client_and_subject: tuple[TestClient, str]) -> None:
    client, _ = client_and_subject
    assert client.get("/media/s-ffffffff/raw/audio.m4a").status_code == 404


def test_symlink_leaving_files_is_404(client_and_subject: tuple[TestClient, str], settings: Settings) -> None:
    client, subject_id = client_and_subject
    folder: Path = settings.home / "subjects" / subject_id
    (folder / "files" / "raw" / "escape.sqlite").symlink_to(folder / "subject.sqlite")
    assert client.get(f"/media/{subject_id}/raw/escape.sqlite").status_code == 404
