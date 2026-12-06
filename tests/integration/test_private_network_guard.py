from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import BaseModel

from organon.api.app import create_app
from organon.api.registry import OPERATIONS, operation
from organon.settings import Settings

TAILSCALE = {"Tailscale-User-Login": "learner@example.org", "Tailscale-User-Name": "Learner"}
NEW_SUBJECT = {"title": "Spanish", "language": "es"}
README = Path(__file__).resolve().parents[2] / "README.md"


class Empty(BaseModel):
    pass


@pytest.fixture
def dummy_agent_write() -> Iterator[None]:
    @operation("dummy_agent_write", who={"agent"}, writes=True)
    def dummy(body: Empty) -> Empty:
        return Empty()

    yield
    OPERATIONS.pop("dummy_agent_write")



def test_create_subject_through_tailscale_is_refused(settings: Settings) -> None:
    client = TestClient(create_app(settings))
    response = client.post("/api/v1/create_subject", json=NEW_SUBJECT, headers=TAILSCALE)
    assert response.status_code == 403
    assert response.json() == {
        "errors": [
            {
                "field": None,
                "code": "private_network_write",
                "message": "Agent write operations are allowed only from the computer.",
            }
        ]
    }
    assert client.post("/api/v1/list_subjects", json={}).json() == {"subjects": []}


def test_refusal_comes_before_input_validation(settings: Settings) -> None:
    client = TestClient(create_app(settings))
    response = client.post("/api/v1/create_subject", json={}, headers=TAILSCALE)
    assert response.status_code == 403


def test_create_subject_from_computer_passes(settings: Settings) -> None:
    response = TestClient(create_app(settings)).post("/api/v1/create_subject", json=NEW_SUBJECT)
    assert response.status_code == 200


def test_read_through_tailscale_passes(settings: Settings) -> None:
    response = TestClient(create_app(settings)).post("/api/v1/list_subjects", json={}, headers=TAILSCALE)
    assert response.status_code == 200


def test_guard_applies_to_new_operations(dummy_agent_write: None, settings: Settings) -> None:
    client = TestClient(create_app(settings))
    assert client.post("/api/v1/dummy_agent_write", json={}, headers=TAILSCALE).status_code == 403
    assert client.post("/api/v1/dummy_agent_write", json={}).status_code == 200


def test_readme_documents_commands() -> None:
    text = README.read_text(encoding="utf-8")
    assert "tailscale serve --bg 8770" in text
    assert "tailscale serve --https=443 off" in text
