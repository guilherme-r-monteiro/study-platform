from corpus_api import add_markdown, call, new_subject, outline_leaves
from fastapi.testclient import TestClient

from organon.settings import Settings
from tests.media_seed import END_S, START_S, seed_audio_leaf

PAST_END_S = 500.0


def _span(client: TestClient, subject_id: str, unit_id: str) -> dict:
    return call(client, "get_media_span", {"subject_id": subject_id, "unit_id": unit_id})


def test_span_of_audio_leaf(client: TestClient, test_settings: Settings) -> None:
    subject_id = new_subject(client)
    unit_id = seed_audio_leaf(test_settings.home, subject_id)

    span = _span(client, subject_id, unit_id)

    assert (span["start_s"], span["end_s"]) == (START_S, END_S)
    assert span["media_url"].startswith(f"/media/{subject_id}/raw/")
    assert (span["media_type"], span["mime"]) == ("audio", "audio/mp4")
    assert span["last_position_s"] is None
    assert client.get(span["media_url"]).status_code == 200


def test_text_unit_is_not_media(client: TestClient) -> None:
    subject_id = new_subject(client)
    source_id, _ = add_markdown(client, subject_id)
    unit_id = outline_leaves(client, subject_id, source_id)[0]["unit_id"]

    response = client.post("/api/v1/get_media_span", json={"subject_id": subject_id, "unit_id": unit_id})

    assert response.status_code == 422
    assert response.json()["errors"][0]["code"] == "not_media_unit"


def test_position_is_clamped_and_kept(client: TestClient, test_settings: Settings) -> None:
    subject_id = new_subject(client)
    unit_id = seed_audio_leaf(test_settings.home, subject_id)
    body = {"subject_id": subject_id, "unit_id": unit_id}

    late = call(client, "save_media_position", {**body, "position_s": PAST_END_S})
    assert late == {"saved": True, "position_s": END_S}
    assert _span(client, subject_id, unit_id)["last_position_s"] == END_S

    early = call(client, "save_media_position", {**body, "position_s": 0})
    assert early == {"saved": True, "position_s": START_S}
    assert _span(client, subject_id, unit_id)["last_position_s"] == START_S
