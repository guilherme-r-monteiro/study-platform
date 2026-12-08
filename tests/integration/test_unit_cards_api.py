import sqlite3
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from corpus_api import QUIJOTE, add_markdown, call, new_subject, outline_leaves, wait_job
from organon.settings import Settings
from organon.store.db import open_subject

BAD_QUOTE = "En un lugar de la Castilla"


def passages(client: TestClient, subject_id: str, unit_id: str) -> list[dict[str, Any]]:
    return call(client, "get_unit", {"subject_id": subject_id, "unit_id": unit_id, "format": "passages"})["passages"]


@pytest.fixture
def corpus(client: TestClient) -> dict[str, str]:
    subject_id = new_subject(client)
    source_id, job = add_markdown(client, subject_id)
    assert job["state"] == "done", job
    first, second = outline_leaves(client, subject_id, source_id)[:2]
    other = passages(client, subject_id, second["unit_id"])[0]
    return {
        "subject": subject_id,
        "source": source_id,
        "unit": first["unit_id"],
        "passage": passages(client, subject_id, first["unit_id"])[0]["passage_id"],
        "other_unit": second["unit_id"],
        "other_passage": other["passage_id"],
        "other_quote": other["text"][:30],
    }


def card(corpus: dict[str, str], **fields: Any) -> dict[str, Any]:
    cite = {"passage_id": corpus["passage"], "quote": "En un lugar de la Mancha"}
    return {
        "subject_id": corpus["subject"],
        "unit_id": corpus["unit"],
        "summary": "First summary",
        "key_terms": [{"term": "hidalgo"}],
        "prerequisites": [],
        "citations": [cite],
        "idea_units": [{"text": "The hidalgo lives in La Mancha.", "citations": [cite]}],
        **fields,
    }


def errors_of(client: TestClient, op: str, body: dict[str, Any], status: int) -> list[tuple[str, str]]:
    response = client.post(f"/api/v1/{op}", json=body)
    assert response.status_code == status, response.text
    return [(error["code"], error["field"]) for error in response.json()["errors"]]


def card_rows(settings: Settings, subject_id: str) -> tuple[int, int]:
    conn = open_subject(settings.home, subject_id)
    try:
        return tuple(conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0] for table in ("unit_card", "citation"))
    finally:
        conn.close()


def test_one_bad_citation_rejects_card_and_lists_field(
    client: TestClient, test_settings: Settings, corpus: dict[str, str]
) -> None:
    citations = [
        {"passage_id": corpus["passage"], "quote": "En un lugar de la Mancha"},
        {"passage_id": corpus["passage"], "quote": BAD_QUOTE},
    ]
    response = client.post("/api/v1/put_unit_card", json=card(corpus, citations=citations))
    assert response.status_code == 422, response.text
    [error] = response.json()["errors"]
    assert (error["code"], error["field"]) == ("citation_mismatch", "citations[1].quote")
    assert error["message"].startswith("best position 0, similarity 0.")
    assert ': "En un lugar de la' in error["message"]
    assert card_rows(test_settings, corpus["subject"]) == (0, 0)


def test_unknown_passage_of_an_idea_unit_is_listed_with_the_other_failures(
    client: TestClient, corpus: dict[str, str]
) -> None:
    body = card(
        corpus,
        citations=[{"passage_id": corpus["passage"], "quote": BAD_QUOTE}],
        idea_units=[{"text": "x", "citations": [{"passage_id": "p-0000000000000000", "quote": BAD_QUOTE}]}],
    )
    assert errors_of(client, "put_unit_card", body, 422) == [
        ("citation_mismatch", "citations[0].quote"),
        ("unknown_passage", "idea_units[0].citations[0].passage_id"),
    ]


def test_stored_card_comes_back_with_citations_and_idea_units(client: TestClient, corpus: dict[str, str]) -> None:
    stored = call(client, "put_unit_card", card(corpus))
    assert [citation["match_position"] >= 0 for citation in stored["citations"]] == [True]
    read = call(client, "get_unit_card", {"subject_id": corpus["subject"], "unit_id": corpus["unit"]})
    assert (read["card_id"], read["summary"], read["author"]) == (stored["card_id"], "First summary", "agent")
    assert read["key_terms"] == [{"term": "hidalgo", "definition": None}]
    assert read["citations"][0]["citation_id"] == stored["citations"][0]["citation_id"]
    assert read["citations"][0]["quote"] == "En un lugar de la Mancha"
    [idea] = read["idea_units"]
    assert idea["idea_unit_id"] == stored["idea_units"][0]["idea_unit_id"]
    assert [citation["passage_id"] for citation in idea["citations"]] == [corpus["passage"]]


def test_latest_card_in_outline(client: TestClient, corpus: dict[str, str]) -> None:
    call(client, "put_unit_card", card(corpus))
    call(client, "put_unit_card", card(corpus, summary="Second summary"))
    outline = {"subject_id": corpus["subject"], "source_id": corpus["source"]}
    assert str(call(client, "get_outline", {**outline, "with_cards": True})).count("Second summary") == 1
    assert "First summary" not in str(call(client, "get_outline", {**outline, "with_cards": True}))
    assert "Second summary" not in str(call(client, "get_outline", outline))


def test_citation_outside_unit_rejected(client: TestClient, corpus: dict[str, str]) -> None:
    outside = [{"passage_id": corpus["other_passage"], "quote": corpus["other_quote"]}]
    assert errors_of(client, "put_unit_card", card(corpus, citations=outside), 422) == [
        ("citation_outside_unit", "citations[0].passage_id")
    ]
    call(client, "put_unit_card", card(corpus, citations=outside, prerequisites=[corpus["other_unit"]]))


def test_unknown_prerequisite_and_missing_card_are_typed(client: TestClient, corpus: dict[str, str]) -> None:
    assert errors_of(client, "put_unit_card", card(corpus, prerequisites=["u-0000000000"]), 404) == [
        ("unknown_unit", "prerequisites[0]")
    ]
    read = {"subject_id": corpus["subject"], "unit_id": corpus["unit"]}
    assert errors_of(client, "get_unit_card", read, 404) == [("unknown_card", "unit_id")]


def test_verify_citation(client: TestClient, corpus: dict[str, str]) -> None:
    body = {"subject_id": corpus["subject"], "passage_id": corpus["passage"], "quote": "de cuyo nombre no quiero"}
    answer = call(client, "verify_citation", body)
    assert (answer["match"], answer["similarity"]) == (True, 1.0)
    assert errors_of(client, "verify_citation", {**body, "passage_id": "p-0000000000000000"}, 404) == [
        ("unknown_passage", "passage_id")
    ]


def reingest(client: TestClient, corpus: dict[str, str]) -> dict[str, Any]:
    body = {"subject_id": corpus["subject"], "source_id": corpus["source"]}
    return wait_job(client, call(client, "reingest_source", body)["job_id"])


def test_cited_source_survives_reingest_and_structure_edit(client: TestClient, corpus: dict[str, str]) -> None:
    call(client, "put_unit_card", card(corpus))
    job = reingest(client, corpus)
    assert job["state"] == "done", job
    call(
        client,
        "edit_structure",
        {"subject_id": corpus["subject"], "op": "rename", "args": {"unit_id": corpus["unit"], "title": "New"},
         "reason": "test"},
    )


def test_reingest_that_drops_a_cited_passage_fails_and_keeps_the_corpus(
    client: TestClient, test_settings: Settings, corpus: dict[str, str]
) -> None:
    call(client, "put_unit_card", card(corpus))
    conn: sqlite3.Connection = open_subject(test_settings.home, corpus["subject"])
    try:
        raw = conn.execute("SELECT raw_path FROM source WHERE id = ?", (corpus["source"],)).fetchone()[0]
    finally:
        conn.close()
    [raw_file] = list(test_settings.home.rglob(Path(raw).name))
    raw_file.chmod(0o600)
    raw_file.write_text(QUIJOTE.read_text(encoding="utf-8").replace("En un lugar", "En otro lugar"), encoding="utf-8")
    job = reingest(client, corpus)
    assert (job["state"], job["error"]["code"]) == ("failed", "ingest_failed")
    assert corpus["passage"] in job["error"]["message"]
    assert corpus["passage"] in [p["passage_id"] for p in passages(client, corpus["subject"], corpus["unit"])]
