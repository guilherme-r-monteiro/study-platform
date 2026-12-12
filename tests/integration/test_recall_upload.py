from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from organon.speech import recall_jobs
from organon.speech.transcriber import Segment
from tests.integration.corpus_api import call, wait_job
from tests.integration.item_seeds import PATH_ID
from tests.integration.session_seeds import seed_session

WAV = Path(__file__).resolve().parents[1] / "fixtures" / "corpus" / "es-recall-6s.wav"


@pytest.fixture(autouse=True)
def stub_transcriber(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(recall_jobs, "transcribe", lambda *args: [Segment(0.0, 1.0, "hola"), Segment(1.0, 2.0, "mundo")])


def _recall(client: TestClient) -> tuple[str, str]:
    seeded = seed_session(client)
    recall = call(client, "start_recall", {"subject_id": seeded.subject_id, "path_id": PATH_ID,
                                           "unit_id": seeded.leaves[0], "mode": "spoken"})
    return seeded.subject_id, recall["recall_id"]


def _upload(client: TestClient, subject_id: str, recall_id: str, media_type: str, data: bytes):
    return client.post("/api/v1/upload_recall_audio", data={"subject_id": subject_id, "recall_id": recall_id},
                       files={"file": ("rec", data, media_type)})


def test_upload_starts_transcription_job(client: TestClient) -> None:
    subject_id, recall_id = _recall(client)
    response = _upload(client, subject_id, recall_id, "audio/wav", WAV.read_bytes())
    assert response.status_code == 200, response.text
    assert wait_job(client, response.json()["job_id"])["state"] == "done"
    recall = call(client, "get_recall", {"subject_id": subject_id, "recall_id": recall_id})
    assert (recall["transcript_state"], recall["transcript"]) == ("done", "hola mundo")
    stored = client.app.state.context.settings.home / "subjects" / subject_id / "files" / "inputs" / "recall"
    assert (stored / f"{recall_id}.wav").is_file()


def test_unsupported_media_type(client: TestClient) -> None:
    subject_id, recall_id = _recall(client)
    response = _upload(client, subject_id, recall_id, "text/plain", b"hello")
    assert response.status_code == 422 and response.json()["errors"][0]["code"] == "unsupported_media_type"


def test_codec_parameter_is_accepted(client: TestClient) -> None:
    subject_id, recall_id = _recall(client)
    assert _upload(client, subject_id, recall_id, "audio/webm;codecs=opus", WAV.read_bytes()).status_code == 200
