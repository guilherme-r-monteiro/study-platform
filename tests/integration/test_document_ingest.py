import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from corpus_api import call, new_subject, outline_leaves, wait_job
from organon.plugins.index_file import REPOSITORY_ROOT

CORPUS = REPOSITORY_ROOT / "tests" / "fixtures" / "corpus"


def add_file(client: TestClient, subject_id: str, path: Path, source_type: str) -> tuple[str, dict]:
    added = call(
        client,
        "add_source",
        {"subject_id": subject_id, "file_path": str(path), "type": source_type, "language": "es", "title": path.name},
    )
    return added["source_id"], wait_job(client, added["job_id"])


@pytest.mark.parametrize(("kind", "source_type"), [("pptx", "slides"), ("epub", "book"), ("html", "web")])
def test_corpus_document_gives_oracle_tree(client: TestClient, kind: str, source_type: str) -> None:
    subject_id = new_subject(client)
    call(client, "update_corpus_params", {"subject_id": subject_id, "leaf_min_words": 1})
    source_id, job = add_file(client, subject_id, CORPUS / f"es-quijote.{kind}", source_type)
    assert job["state"] == "done", job
    expected = json.loads((CORPUS / "expected" / f"es-quijote-{kind}.json").read_text(encoding="utf-8"))
    leaves = outline_leaves(client, subject_id, source_id)
    assert [leaf["title"] for leaf in leaves] == expected["leaf_titles"]
    first = call(client, "get_unit", {"subject_id": subject_id, "unit_id": leaves[0]["unit_id"], "format": "passages"})
    assert first["path"][:-1] == [expected["parents"][leaves[0]["title"]]]
    assert first["passages"]


@pytest.mark.parametrize(("kind", "source_type"), [("epub", "book"), ("pptx", "slides"), ("html", "web")])
def test_unreadable_file_fails_job_with_code(client: TestClient, tmp_path: Path, kind: str, source_type: str) -> None:
    broken = tmp_path / f"broken.{kind}"
    broken.write_bytes(b"\x00\x01 not a document")
    subject_id = new_subject(client)
    source_id, job = add_file(client, subject_id, broken, source_type)
    assert job["state"] == "failed", job
    assert job["error"]["code"] == "unreadable_file"
    assert outline_leaves(client, subject_id, source_id) == []
