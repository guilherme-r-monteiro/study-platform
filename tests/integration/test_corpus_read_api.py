import json

from fastapi.testclient import TestClient

from corpus_api import QUIJOTE, add_markdown, call, new_subject, outline_leaves

EXPECTED = QUIJOTE.parent / "expected" / "es-quijote-md.json"


def ingested(client: TestClient) -> tuple[str, str, list[dict]]:
    subject_id = new_subject(client)
    source_id, job = add_markdown(client, subject_id)
    assert job["state"] == "done", job
    return subject_id, source_id, outline_leaves(client, subject_id, source_id)


def test_unit_text_equals_joined_passages(client: TestClient) -> None:
    subject_id, source_id, leaves = ingested(client)
    expected = json.loads(EXPECTED.read_text(encoding="utf-8"))
    assert [leaf["title"] for leaf in leaves] == expected["leaf_titles"]
    first = leaves[0]["unit_id"]
    with_passages = call(client, "get_unit", {"subject_id": subject_id, "unit_id": first, "format": "passages"})
    as_text = call(client, "get_unit", {"subject_id": subject_id, "unit_id": first, "format": "text"})
    assert with_passages["passages"][0]["text"].startswith("En un lugar de la Mancha")
    assert "\n\n".join(p["text"] for p in with_passages["passages"]) == as_text["text"]
    assert as_text["passages"] == []
    assert with_passages["path"] == ["Capítulo 1", "1.1"]
    assert with_passages["source"]["source_id"] == source_id
    chapter = call(client, "get_outline", {"subject_id": subject_id, "source_id": source_id})["units"][0]
    whole = call(client, "get_unit", {"subject_id": subject_id, "unit_id": chapter["unit_id"], "format": "text"})
    parts = [call(client, "get_unit", {"subject_id": subject_id, "unit_id": c["unit_id"], "format": "text"})["text"] for c in chapter["children"]]
    assert whole["text"] == "\n\n".join(parts)


def test_context_crosses_leaf_boundary(client: TestClient) -> None:
    subject_id, _, leaves = ingested(client)
    first = call(client, "get_unit", {"subject_id": subject_id, "unit_id": leaves[0]["unit_id"], "format": "passages"})
    second = call(client, "get_unit", {"subject_id": subject_id, "unit_id": leaves[1]["unit_id"], "format": "passages"})
    last_of_first = first["passages"][-1]["passage_id"]
    context = call(client, "get_context", {"subject_id": subject_id, "passage_id": last_of_first, "before": 0, "after": 1})
    assert context["center_passage_id"] == last_of_first
    assert [p["passage_id"] for p in context["passages"]] == [last_of_first, second["passages"][0]["passage_id"]]
    assert context["passages"][1]["unit_id"] == leaves[1]["unit_id"]
    missing = client.post("/api/v1/get_passage", json={"subject_id": subject_id, "passage_id": "p-0000000000000000"})
    assert (missing.status_code, missing.json()["errors"][0]["code"]) == (404, "unknown_passage")
