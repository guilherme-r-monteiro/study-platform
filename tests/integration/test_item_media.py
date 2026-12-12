import hashlib
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from organon.settings import Settings
from tests.integration.corpus_api import call
from tests.integration.item_seeds import PATH_ID
from tests.integration.session_seeds import QUOTE_PLACE, SESSION_NOW, Seeded, seed_path_items
from tests.media_seed import AUDIO, seed_audio_leaf, seed_file_source

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
DRAWING = FIXTURES / "corpus" / "drawing.png"
BOX = FIXTURES / "media" / "box.glb"
AUDIO_FILE_NAME = f"{hashlib.sha256(AUDIO.read_bytes()).hexdigest()}.m4a"


@pytest.fixture
def seeded(client: TestClient, test_settings: Settings) -> Seeded:
    seeded = seed_path_items(client)
    seed_audio_leaf(test_settings.home, seeded.subject_id)
    seed_file_source(test_settings.home, seeded.subject_id, "src-drawing", DRAWING, "text")
    seed_file_source(test_settings.home, seeded.subject_id, "src-box", BOX, "text")
    return seeded


def _card(seeded: Seeded, media: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "type": "flashcard@1",
        "unit_id": seeded.leaves[0],
        "body": {"front": "Mire y escuche"},
        "answer": {"back": QUOTE_PLACE},
        "media": media,
        "citations": [{"passage_id": seeded.passages[0], "quote": QUOTE_PLACE}],
    }


def _add(client: TestClient, seeded: Seeded, media: list[dict[str, Any]]) -> Any:
    body = {"subject_id": seeded.subject_id, "path_id": PATH_ID, "items": [_card(seeded, media)]}
    return client.post("/api/v1/add_items", json=body)


def _first_error(response: Any) -> dict[str, Any]:
    assert response.status_code == 422, response.text
    return response.json()["errors"][0]


def test_range_outside_duration_rejected(client: TestClient, seeded: Seeded) -> None:
    error = _first_error(_add(client, seeded, [{"kind": "audio_range", "source_id": "src-audio", "start_s": 80, "end_s": 200}]))
    assert error["field"].startswith("items[0].media[0]")
    assert error["code"] == "schema_violation"


def test_range_inside_duration_accepted(client: TestClient, seeded: Seeded) -> None:
    assert _add(client, seeded, [{"kind": "audio_range", "source_id": "src-audio", "start_s": 2, "end_s": 4}]).status_code == 200


@pytest.mark.parametrize(
    "entry",
    [
        {"kind": "audio_range", "source_id": "src-audio", "start_s": 4, "end_s": 4},
        {"kind": "audio_range", "source_id": "src-audio", "start_s": -1, "end_s": 4},
        {"kind": "audio_range", "source_id": "src-none", "start_s": 1, "end_s": 4},
        {"kind": "image", "source_id": "src-drawing", "file": "raw/missing.png", "alt": "x"},
        {"kind": "image", "source_id": "src-drawing", "file": "../subject.sqlite", "alt": "x"},
        {"kind": "image", "source_id": "src-drawing", "file": "raw/drawing.png"},
        {"kind": "image_region", "source_id": "src-drawing", "file": "raw/drawing.png", "alt": "x", "region": [0, 0, 1.5, 1]},
        {"kind": "image_region", "source_id": "src-drawing", "file": "raw/drawing.png", "alt": "x", "region": [0.5, 0, 0.2, 1]},
        {"kind": "model3d", "source_id": "src-box", "file": "raw/drawing.png", "alt": "x"},
        {"kind": "sound", "source_id": "src-audio"},
    ],
)
def test_bad_reference_rejected_with_its_field(client: TestClient, seeded: Seeded, entry: dict[str, Any]) -> None:
    good = {"kind": "image", "source_id": "src-drawing", "file": "raw/drawing.png", "alt": "Cajas"}
    error = _first_error(_add(client, seeded, [good, entry]))
    assert error["field"].startswith("items[0].media[1]")
    assert error["code"] == "schema_violation"


def test_more_than_ten_entries_rejected(client: TestClient, seeded: Seeded) -> None:
    entry = {"kind": "image", "source_id": "src-drawing", "file": "raw/drawing.png", "alt": "Cajas"}
    assert _add(client, seeded, [entry] * 11).status_code == 422


def test_session_media_urls(client: TestClient, seeded: Seeded) -> None:
    media = [
        {"kind": "image_region", "source_id": "src-drawing", "file": "raw/drawing.png", "region": [0, 0, 0.4, 1], "alt": "Caja"},
        {"kind": "audio_range", "source_id": "src-audio", "start_s": 2, "end_s": 4},
        {"kind": "model3d", "source_id": "src-box", "file": "raw/box.glb", "alt": "Cubo"},
    ]
    item_id = _add(client, seeded, media).json()["item_ids"][0]
    call(client, "_test/clock", {"now": SESSION_NOW})
    call(client, "_test/prebuild", {"subject_id": seeded.subject_id, "path_id": PATH_ID})
    today = call(client, "get_today", {"subject_id": seeded.subject_id, "device": "computer"})
    shown = next(item for item in today["items"] if item["item_id"] == item_id)["media"]
    folder = f"/media/{seeded.subject_id}"
    assert [entry["url"] for entry in shown] == [
        f"{folder}/raw/drawing.png",
        f"{folder}/raw/{AUDIO_FILE_NAME}#t=2,4",
        f"{folder}/raw/box.glb",
    ]
    assert [entry["kind"] for entry in shown] == ["image_region", "audio_range", "model3d"]
    assert shown[0]["region"] == [0, 0, 0.4, 1]
    for entry in shown:
        assert client.get(entry["url"].split("#")[0]).status_code == 200
    again = call(client, "get_session", {"subject_id": seeded.subject_id, "session_id": today["session_id"]})
    assert next(item for item in again["items"] if item["item_id"] == item_id)["media"] == shown


def test_open_item_gives_media_urls(client: TestClient, seeded: Seeded) -> None:
    entry = {"kind": "image", "source_id": "src-drawing", "file": "raw/drawing.png", "alt": "Cajas"}
    item_id = _add(client, seeded, [entry]).json()["item_ids"][0]
    opened = call(client, "open_item", {"subject_id": seeded.subject_id, "item_id": item_id, "context": "practice",
                                        "device": "phone"})
    assert opened["item"]["media"][0]["url"] == f"/media/{seeded.subject_id}/raw/drawing.png"


def test_items_without_media_have_an_empty_list(client: TestClient, seeded: Seeded) -> None:
    call(client, "_test/clock", {"now": SESSION_NOW})
    call(client, "_test/prebuild", {"subject_id": seeded.subject_id, "path_id": PATH_ID})
    today = call(client, "get_today", {"subject_id": seeded.subject_id, "device": "computer"})
    assert all(item["media"] == [] for item in today["items"])
