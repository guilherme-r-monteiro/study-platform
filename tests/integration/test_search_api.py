import pytest
from fastapi.testclient import TestClient

from corpus_api import add_markdown, call, new_subject, outline_leaves
from organon.corpus import embedding
from organon.corpus.tokens import count_tokens
from organon.errors import ErrorCode, Invalid
from organon.settings import Settings
from organon.store.db import open_subject

SMALL_LIMIT = 50


def indexed(client: TestClient) -> tuple[str, str]:
    subject_id = new_subject(client)
    source_id, job = add_markdown(client, subject_id, title="Don Quijote")
    assert job["state"] == "done", job
    call(client, "_test/run_jobs", {})
    return subject_id, source_id


def search(client: TestClient, subject_id: str, query: str, **fields: object) -> dict:
    return call(client, "search", {"subject_id": subject_id, "query": query, **fields})


def test_lexical_ignores_diacritics(client: TestClient) -> None:
    subject_id, _ = indexed(client)
    answer = search(client, subject_id, "vivia", mode="lexical")
    texts = [p["text"] for result in answer["results"] for p in result["passages"]]
    assert any("vivía un hidalgo" in text for text in texts)
    assert answer["results"][0]["scores"]["lexical"] is not None
    assert answer["results"][0]["scores"]["semantic"] is None


def test_results_are_leaf_units_with_locators(client: TestClient) -> None:
    subject_id, source_id = indexed(client)
    leaf_ids = {leaf["unit_id"] for leaf in outline_leaves(client, subject_id, source_id)}
    answer = search(client, subject_id, "hidalgo de la Mancha", k=5)
    assert 1 <= len(answer["results"]) <= 5
    for result in answer["results"]:
        assert result["unit_id"] in leaf_ids
        assert result["source"] == {"source_id": source_id, "title": "Don Quijote"}
        assert result["unit_path"][-1] == result["unit_title"]
        assert result["passages"]
        assert all(p["locator"]["line_start"] >= 1 for p in result["passages"])
        assert result["text"]
    assert answer["model"]["name"]


def test_max_tokens_cuts_each_result(client: TestClient) -> None:
    subject_id, _ = indexed(client)
    answer = search(client, subject_id, "hidalgo", max_tokens=SMALL_LIMIT)
    assert answer["results"]
    for result in answer["results"]:
        assert count_tokens(result["text"]) <= SMALL_LIMIT
        assert sum(count_tokens(p["text"]) for p in result["passages"]) <= SMALL_LIMIT
    assert any(result["truncated"] for result in answer["results"])


def test_related_units_of_unknown_unit_is_404(client: TestClient) -> None:
    subject_id, _ = indexed(client)
    response = client.post("/api/v1/related_units", json={"subject_id": subject_id, "unit_id": "u-none"})
    assert response.status_code == 404
    assert response.json()["errors"][0]["code"] == "unknown_unit"


def test_ingest_without_model_keeps_lexical_search(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    def missing_model(texts: list[str], kind: str) -> list:
        raise Invalid(ErrorCode.MODEL_NOT_INSTALLED, "no model")

    monkeypatch.setattr(embedding, "embed", missing_model)
    subject_id, _ = indexed(client)
    assert search(client, subject_id, "vivia", mode="lexical")["results"]
    response = client.post("/api/v1/search", json={"subject_id": subject_id, "query": "vivia", "mode": "semantic"})
    assert response.status_code == 422
    assert response.json()["errors"][0]["code"] == "model_not_installed"


def test_hybrid_search_without_model_gives_lexical_results_and_a_warning(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def missing_model(texts: list[str], kind: str) -> list:
        raise Invalid(ErrorCode.MODEL_NOT_INSTALLED, "no model")

    monkeypatch.setattr(embedding, "embed", missing_model)
    subject_id, source_id = indexed(client)
    answer = search(client, subject_id, "vivia")
    assert answer["results"]
    assert answer["warnings"] == ["lexical_only"]
    unit_id = outline_leaves(client, subject_id, source_id)[0]["unit_id"]
    related = call(client, "related_units", {"subject_id": subject_id, "unit_id": unit_id})
    assert related == {"units": [], "warnings": ["no_vectors"]}


def test_search_with_model_has_no_warning(client: TestClient) -> None:
    subject_id, _ = indexed(client)
    assert search(client, subject_id, "hidalgo")["warnings"] == []


def test_structure_edit_keeps_vectors_and_indexes_new_title(client: TestClient, test_settings: Settings) -> None:
    subject_id, source_id = indexed(client)
    first = outline_leaves(client, subject_id, source_id)[0]
    before = index_counts(test_settings, subject_id)
    call(client, "edit_structure", {"subject_id": subject_id, "op": "rename", "args": {"unit_id": first["unit_id"], "title": "Zarabanda"}, "reason": "test"})
    assert index_counts(test_settings, subject_id) == before
    assert search(client, subject_id, "hidalgo", mode="semantic")["results"]
    renamed = search(client, subject_id, "Zarabanda", mode="lexical")["results"]
    assert renamed[0]["unit_title"] == "Zarabanda"


def index_counts(settings: Settings, subject_id: str) -> tuple[int, int, int]:
    conn = open_subject(settings.home, subject_id)
    try:
        return tuple(
            conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
            for table in ("passage", "passage_vector", "passage_fts")
        )
    finally:
        conn.close()


def test_structure_edit_without_model_still_succeeds(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    subject_id, source_id = indexed(client)
    first = outline_leaves(client, subject_id, source_id)[0]

    def missing_model(texts: list[str], kind: str) -> list:
        raise Invalid(ErrorCode.MODEL_NOT_INSTALLED, "no model")

    monkeypatch.setattr(embedding, "embed", missing_model)
    call(client, "edit_structure", {"subject_id": subject_id, "op": "rename", "args": {"unit_id": first["unit_id"], "title": "Zarabanda"}, "reason": "test"})
    assert search(client, subject_id, "Zarabanda", mode="lexical")["results"][0]["unit_title"] == "Zarabanda"
