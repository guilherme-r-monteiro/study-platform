import hashlib
import os
import shutil
import sqlite3
import threading
from collections.abc import Iterator
from datetime import datetime
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from organon.api.app import create_app
from organon.corpus.intake import add_source
from organon.corpus.models import AddSourceIn
from organon.errors import ErrorCode, OrganonError
from organon.jobs.runner import JobRunner
from organon.settings import Settings
from organon.store.db import open_subject

CORPUS = Path(__file__).resolve().parents[1] / "fixtures" / "corpus"
PDF = CORPUS / "es-quijote-toc.pdf"
AUDIO = CORPUS / "es-quijote-90s.m4a"
ENTERED_AT = datetime.fromisoformat("2026-12-06T10:00:00+00:00")


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:
        return None


@pytest.fixture
def file_server(tmp_path: Path) -> Iterator[str]:
    served = tmp_path / "served"
    served.mkdir()
    shutil.copy(AUDIO, served / "a.m4a")
    shutil.copy(AUDIO, served / "b.m4a")
    shutil.copy(PDF, served / "no-extension")
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietHandler, directory=str(served)))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()
    server.server_close()


@pytest.fixture
def client(test_settings: Settings) -> TestClient:
    return TestClient(create_app(test_settings))


@pytest.fixture
def subject_id(client: TestClient) -> str:
    return client.post("/api/v1/create_subject", json={"title": "Spanish", "language": "es"}).json()["subject_id"]


def _add(client: TestClient, subject_id: str, **fields: Any) -> Any:
    body = {"subject_id": subject_id, "type": "pdf", "language": "es", "title": "Quijote", **fields}
    return client.post("/api/v1/add_source", json=body)


def _run_jobs(client: TestClient) -> None:
    client.post("/api/v1/_test/run_jobs", json={})


def _job(client: TestClient, job_id: str) -> dict[str, Any]:
    return client.post("/api/v1/get_job", json={"job_id": job_id}).json()


def _sources(client: TestClient, subject_id: str) -> list[dict[str, Any]]:
    return client.post("/api/v1/list_sources", json={"subject_id": subject_id}).json()["sources"]


def _raw(settings: Settings, subject_id: str, name: str) -> Path:
    return settings.home / "subjects" / subject_id / "files" / "raw" / name


def _row_count(settings: Settings, subject_id: str) -> int:
    conn = open_subject(settings.home, subject_id)
    try:
        return int(conn.execute("SELECT count(*) FROM source").fetchone()[0])
    finally:
        conn.close()


def test_local_file_is_copied_unchanged(
    client: TestClient, subject_id: str, test_settings: Settings, tmp_path: Path
) -> None:
    original = tmp_path / "book.pdf"
    shutil.copy(PDF, original)
    before = original.stat()
    answer = _add(client, subject_id, file_path=str(original)).json()
    _run_jobs(client)
    assert _job(client, answer["job_id"])["state"] == "done"
    raw = _raw(test_settings, subject_id, f"{_sha256(PDF)}.pdf")
    assert raw.read_bytes() == PDF.read_bytes()
    assert not os.access(raw, os.W_OK)
    assert (raw.stat().st_mode & 0o777) == 0o444
    assert original.exists()
    assert original.read_bytes() == PDF.read_bytes()
    assert original.stat().st_mtime_ns == before.st_mtime_ns


def test_origin_record_fields(client: TestClient, subject_id: str, tmp_path: Path) -> None:
    client.post("/api/v1/_test/clock", json={"now": ENTERED_AT.isoformat()})
    original = tmp_path / "book.pdf"
    shutil.copy(PDF, original)
    _add(client, subject_id, file_path=str(original), license_note="public domain", title="Quijote PDF")
    _run_jobs(client)
    source = _sources(client, subject_id)[0]
    assert source["title"] == "Quijote PDF"
    assert source["type"] == "pdf"
    assert source["language"] == "es"
    assert source["origin_path"] == str(original)
    assert source["origin_url"] is None
    assert datetime.fromisoformat(source["entered_at"]) == ENTERED_AT
    assert source["sha256"] == _sha256(PDF)
    assert source["bytes"] == PDF.stat().st_size
    assert source["license_note"] == "public domain"
    assert source["ingest_state"] == "done"


def test_job_result_names_the_placeholder_ingest(client: TestClient, subject_id: str) -> None:
    answer = _add(client, subject_id, file_path=str(PDF)).json()
    _run_jobs(client)
    assert _job(client, answer["job_id"])["result"] == {
        "source_id": answer["source_id"],
        "duplicate": False,
        "ingest": {"ingested": False, "reason": "no ingestor"},
    }


def test_same_file_twice_gives_one_source(client: TestClient, subject_id: str, test_settings: Settings) -> None:
    first = _add(client, subject_id, file_path=str(PDF)).json()
    assert first["duplicate"] is False
    assert first["source_id"].startswith("src-")
    second = _add(client, subject_id, file_path=str(PDF), title="Again").json()
    assert second == {"source_id": first["source_id"], "job_id": first["job_id"], "duplicate": True}
    assert _row_count(test_settings, subject_id) == 1


def test_url_download_with_stub_server(
    client: TestClient, subject_id: str, test_settings: Settings, file_server: str
) -> None:
    url = f"{file_server}/a.m4a"
    answer = _add(client, subject_id, url=url, type="audio", title="Audio").json()
    assert answer["duplicate"] is False
    pending = _sources(client, subject_id)[0]
    assert pending["sha256"] is None
    _run_jobs(client)
    job = _job(client, answer["job_id"])
    assert job["state"] == "done"
    assert job["result"]["duplicate"] is False
    assert _raw(test_settings, subject_id, f"{_sha256(AUDIO)}.m4a").read_bytes() == AUDIO.read_bytes()
    source = _sources(client, subject_id)[0]
    assert source["origin_url"] == url
    assert source["origin_path"] is None
    assert source["sha256"] == _sha256(AUDIO)
    assert source["bytes"] == AUDIO.stat().st_size


def test_url_extension_comes_from_content_type(
    client: TestClient, subject_id: str, test_settings: Settings, file_server: str
) -> None:
    answer = _add(client, subject_id, url=f"{file_server}/no-extension").json()
    _run_jobs(client)
    assert _job(client, answer["job_id"])["state"] == "done"
    names = [path.name for path in (test_settings.home / "subjects" / subject_id / "files" / "raw").iterdir()]
    assert names == [f"{_sha256(PDF)}.bin"]


def test_same_url_twice_returns_the_first_source(client: TestClient, subject_id: str, file_server: str) -> None:
    first = _add(client, subject_id, url=f"{file_server}/a.m4a", type="audio").json()
    second = _add(client, subject_id, url=f"{file_server}/a.m4a", type="audio").json()
    assert second == {"source_id": first["source_id"], "job_id": first["job_id"], "duplicate": True}


def test_url_duplicate_by_hash_after_download(
    client: TestClient, subject_id: str, test_settings: Settings, file_server: str
) -> None:
    first = _add(client, subject_id, url=f"{file_server}/a.m4a", type="audio").json()
    second = _add(client, subject_id, url=f"{file_server}/b.m4a", type="audio").json()
    assert second["duplicate"] is False
    _run_jobs(client)
    assert _job(client, first["job_id"])["result"]["duplicate"] is False
    result = _job(client, second["job_id"])["result"]
    assert result == {"source_id": first["source_id"], "duplicate": True}
    assert _row_count(test_settings, subject_id) == 1
    assert len(list((test_settings.home / "subjects" / subject_id / "files" / "raw").iterdir())) == 1


def test_failed_download_is_typed(
    client: TestClient, subject_id: str, test_settings: Settings, file_server: str
) -> None:
    answer = _add(client, subject_id, url=f"{file_server}/missing.pdf").json()
    _run_jobs(client)
    job = _job(client, answer["job_id"])
    assert job["state"] == "failed"
    assert job["error"]["code"] == "download_failed"
    assert "404" in job["error"]["message"]
    source = _sources(client, subject_id)[0]
    assert source["sha256"] is None
    assert source["ingest_state"] == "failed"
    assert list((test_settings.home / "subjects" / subject_id / "files" / "raw").iterdir()) == []


def test_unreachable_server_is_a_typed_failure(client: TestClient, subject_id: str) -> None:
    answer = _add(client, subject_id, url="http://127.0.0.1:1/a.pdf").json()
    _run_jobs(client)
    assert _job(client, answer["job_id"])["error"]["code"] == "download_failed"


def test_course_parent_record(client: TestClient, subject_id: str) -> None:
    course = _add(client, subject_id, url="https://example.org/course", type="course", title="Course").json()
    assert course["job_id"] is None
    assert course["duplicate"] is False
    child = _add(client, subject_id, file_path=str(PDF), parent_id=course["source_id"]).json()
    _run_jobs(client)
    sources = {source["source_id"]: source for source in _sources(client, subject_id)}
    assert sources[course["source_id"]]["ingest_state"] == "done"
    assert sources[course["source_id"]]["sha256"] is None
    assert sources[child["source_id"]]["parent_id"] == course["source_id"]
    again = _add(client, subject_id, url="https://example.org/course", type="course").json()
    assert again == {"source_id": course["source_id"], "job_id": None, "duplicate": True}


def test_unknown_parent_is_404(client: TestClient, subject_id: str) -> None:
    response = _add(client, subject_id, file_path=str(PDF), parent_id="src-0000000000")
    assert response.status_code == 404
    assert response.json()["errors"][0]["code"] == "unknown_source"


def test_unknown_subject_is_404(client: TestClient) -> None:
    response = _add(client, "s-ffffffff", file_path=str(PDF))
    assert response.status_code == 404
    assert response.json()["errors"][0]["code"] == "unknown_subject"


@pytest.mark.parametrize(
    "fields, code, field",
    [
        ({"url": "https://example.org/a.pdf", "file_path": "/tmp/a.pdf"}, "one_of_url_or_file", "url"),
        ({}, "one_of_url_or_file", "url"),
        ({"file_path": "/nonexistent/a.pdf"}, "file_not_found", "file_path"),
        ({"file_path": "relative/a.pdf"}, "file_not_found", "file_path"),
        ({"file_path": str(CORPUS)}, "file_not_found", "file_path"),
        ({"url": "ftp://example.org/a.pdf"}, "unsupported_url", "url"),
        ({"url": "http://example.org/a.pdf"}, "unsupported_url", "url"),
        ({"url": "file:///etc/passwd"}, "unsupported_url", "url"),
    ],
)
def test_bad_inputs_get_typed_422(client: TestClient, subject_id: str, fields: dict[str, str], code: str, field: str) -> None:
    response = _add(client, subject_id, **fields)
    assert response.status_code == 422
    assert response.json()["errors"][0]["code"] == code
    assert response.json()["errors"][0]["field"] == field


def test_loopback_http_is_refused_outside_test_mode(settings: Settings) -> None:
    plain = TestClient(create_app(settings))
    subject = plain.post("/api/v1/create_subject", json={"title": "x", "language": "es"}).json()["subject_id"]
    response = _add(plain, subject, url="http://127.0.0.1:8797/a.pdf")
    assert response.status_code == 422
    assert response.json()["errors"][0]["code"] == "unsupported_url"


def test_course_needs_a_url(client: TestClient, subject_id: str) -> None:
    response = _add(client, subject_id, file_path=str(PDF), type="course")
    assert response.status_code == 422
    assert response.json()["errors"][0]["code"] == "one_of_url_or_file"


def test_list_sources_pages(client: TestClient, subject_id: str, tmp_path: Path) -> None:
    for n in range(3):
        copy = tmp_path / f"copy-{n}.txt"
        copy.write_text(f"content {n}", encoding="utf-8")
        _add(client, subject_id, file_path=str(copy), type="text", title=f"T{n}")
    first = client.post("/api/v1/list_sources", json={"subject_id": subject_id, "limit": 2}).json()
    assert [s["title"] for s in first["sources"]] == ["T0", "T1"]
    assert first["next_cursor"]
    second = client.post(
        "/api/v1/list_sources", json={"subject_id": subject_id, "limit": 2, "cursor": first["next_cursor"]}
    ).json()
    assert [s["title"] for s in second["sources"]] == ["T2"]
    assert second["next_cursor"] is None


@pytest.mark.parametrize("cursor", ["x", "-1", "²", "١", "9" * 30, "9" * 5000, str(2**63)])
def test_list_sources_rejects_a_bad_cursor(client: TestClient, subject_id: str, cursor: str) -> None:
    response = client.post("/api/v1/list_sources", json={"subject_id": subject_id, "cursor": cursor})
    assert response.status_code == 422
    assert [(e["field"], e["code"]) for e in response.json()["errors"]] == [("cursor", "invalid_cursor")]


def test_list_sources_accepts_the_largest_sqlite_cursor(client: TestClient, subject_id: str) -> None:
    body = {"subject_id": subject_id, "cursor": str(2**63 - 1)}
    assert client.post("/api/v1/list_sources", json=body).json()["sources"] == []


def test_source_table_enforces_the_type_check(test_settings: Settings, client: TestClient, subject_id: str) -> None:
    conn = open_subject(test_settings.home, subject_id)
    try:
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "INSERT INTO source (id, title, type, language, entered_at) VALUES ('src-x', 't', 'bogus', 'es', 'now')"
            )
    finally:
        conn.close()


def test_a_source_whose_job_cannot_be_queued_is_not_kept(test_settings: Settings, client: TestClient, subject_id: str) -> None:
    body = AddSourceIn(subject_id=subject_id, file_path=str(PDF), type="pdf", language="es", title="Quijote")
    with pytest.raises(OrganonError) as raised:
        add_source(body, test_settings, JobRunner(test_settings))
    assert raised.value.code == ErrorCode.UNKNOWN_JOB_KIND
    conn = open_subject(test_settings.home, subject_id)
    try:
        assert conn.execute("SELECT count(*) FROM source").fetchone()[0] == 0
    finally:
        conn.close()
    retry = _add(client, subject_id, file_path=str(PDF)).json()
    assert retry["duplicate"] is False
