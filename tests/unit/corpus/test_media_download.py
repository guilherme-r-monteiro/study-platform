import contextlib
import time
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from organon.api.app import create_app
from organon.corpus import intake, media_download
from organon.errors import ErrorCode, Invalid
from organon.settings import Settings

PAGE_URL = "https://media.example.org/watch/42"
AUDIO_URL = "https://media.example.org/talk.m4a"
DOWNLOADED = b"audio from the media page"
DIRECT = b"audio from a direct link"
JOB_WAIT_S = 10.0


class StubResponse:
    status_code = 200

    def __init__(self, content_type: str, body: bytes) -> None:
        self.headers = {"content-type": content_type}
        self._body = body

    def iter_bytes(self, size: int) -> Iterator[bytes]:
        yield self._body


class StubYoutubeDL:
    urls: list[str] = []

    def __init__(self, options: dict) -> None:
        self._options = options

    def __enter__(self) -> "StubYoutubeDL":
        return self

    def __exit__(self, *args: object) -> None:
        return None

    def download(self, urls: list[str]) -> None:
        StubYoutubeDL.urls.extend(urls)
        Path(self._options["outtmpl"].replace("%(ext)s", "m4a")).write_bytes(DOWNLOADED)


def stub_http(monkeypatch: pytest.MonkeyPatch, content_type: str, body: bytes) -> None:
    monkeypatch.setattr(intake.httpx, "stream", lambda *a, **k: contextlib.nullcontext(StubResponse(content_type, body)))
    monkeypatch.setattr(intake, "ingest_source", lambda *a: {"ingested": False})
    monkeypatch.setattr(media_download.yt_dlp, "YoutubeDL", StubYoutubeDL)
    StubYoutubeDL.urls = []


def finished_job(client: TestClient, job_id: str) -> dict:
    deadline = time.monotonic() + JOB_WAIT_S
    while True:
        client.post("/api/v1/_test/run_jobs", json={})
        job = client.post("/api/v1/get_job", json={"job_id": job_id}).json()
        if job["state"] in ("done", "failed") or time.monotonic() > deadline:
            return job
        time.sleep(0.05)


def raw_file_after_add(settings: Settings, url: str) -> Path:
    with TestClient(create_app(settings)) as client:
        subject = client.post("/api/v1/create_subject", json={"title": "Talks", "language": "es"}).json()["subject_id"]
        body = {"subject_id": subject, "url": url, "type": "audio", "language": "es", "title": "Talk"}
        added = client.post("/api/v1/add_source", json=body).json()
        job = finished_job(client, added["job_id"])
    assert job["state"] == "done", job
    [raw] = (settings.home / "subjects" / subject / "files" / "raw").iterdir()
    return raw


def test_html_page_goes_to_yt_dlp(test_settings: Settings, monkeypatch: pytest.MonkeyPatch) -> None:
    stub_http(monkeypatch, "text/html; charset=utf-8", b"<html></html>")
    raw = raw_file_after_add(test_settings, PAGE_URL)
    assert StubYoutubeDL.urls == [PAGE_URL]
    assert (raw.read_bytes(), raw.suffix) == (DOWNLOADED, ".m4a")


def test_direct_audio_url_does_not_call_yt_dlp(test_settings: Settings, monkeypatch: pytest.MonkeyPatch) -> None:
    stub_http(monkeypatch, "audio/mp4", DIRECT)
    assert raw_file_after_add(test_settings, AUDIO_URL).read_bytes() == DIRECT
    assert StubYoutubeDL.urls == []


def test_yt_dlp_failure_is_a_typed_error(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    class Failing(StubYoutubeDL):
        def download(self, urls: list[str]) -> None:
            raise media_download.yt_dlp.utils.DownloadError("Unsupported URL")

    monkeypatch.setattr(media_download.yt_dlp, "YoutubeDL", Failing)
    with pytest.raises(Invalid) as raised:
        media_download.fetch_media_page(PAGE_URL, tmp_path)
    assert raised.value.code == ErrorCode.MEDIA_DOWNLOAD_FAILED
    assert "Unsupported URL" in raised.value.message
