from fastapi.testclient import TestClient

from tests.integration.corpus_api import call
from tests.integration.item_seeds import PATH_ID, put_path, seeded_path


def _statuses(client: TestClient, subject_id: str) -> dict[str, str]:
    listed = call(client, "list_items", {"subject_id": subject_id, "path_id": PATH_ID})["items"]
    return {item["item_id"]: item["status"] for item in listed}


def test_unit_leaves_and_returns(client: TestClient) -> None:
    subject_id, units, (kept, left) = seeded_path(client)
    assert put_path(client, subject_id, units[:1]) == 2
    assert _statuses(client, subject_id) == {kept: "active", left: "retired"}
    assert put_path(client, subject_id, units) == 3
    assert _statuses(client, subject_id) == {kept: "active", left: "active"}


def test_agent_retired_item_stays_retired(client: TestClient) -> None:
    subject_id, units, (kept, left) = seeded_path(client)
    call(client, "retire_item", {"subject_id": subject_id, "item_id": left, "reason": "wrong"})
    put_path(client, subject_id, units[:1])
    put_path(client, subject_id, units)
    assert _statuses(client, subject_id) == {kept: "active", left: "retired"}
