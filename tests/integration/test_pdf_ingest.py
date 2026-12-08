import hashlib
import json
import sqlite3
from pathlib import Path
from typing import Any

import pymupdf
from fastapi.testclient import TestClient

from corpus_api import call, new_subject, outline_leaves, wait_job
from organon.plugins.index_file import BUILTIN_FOLDER, REPOSITORY_ROOT
from organon.plugins.worker_process import WorkerProcess
from organon.plugins.workers import MEMORY_LIMIT_BYTES, start_limited
from organon.settings import Settings
from organon.store.db import database_path

CORPUS = Path(__file__).resolve().parents[1] / "fixtures" / "corpus"
PLUGIN = REPOSITORY_ROOT / BUILTIN_FOLDER / "pdf"
TIMEOUT_S = 300.0
SCANNED_PAGES = 20
SCANNED_PAGE_SHARE = 0.35


def add_pdf(client: TestClient, name: str) -> tuple[str, str]:
    subject_id = new_subject(client)
    body = {"subject_id": subject_id, "file_path": str(CORPUS / name), "type": "pdf", "language": "es", "title": name}
    answer = call(client, "add_source", body)
    job = wait_job(client, answer["job_id"])
    assert job["state"] == "done", job
    return subject_id, answer["source_id"]


def expected(name: str) -> dict[str, Any]:
    return json.loads((CORPUS / "expected" / name).read_text(encoding="utf-8"))


def parents(client: TestClient, subject_id: str, source_id: str) -> dict[str, str]:
    outline = call(client, "get_outline", {"subject_id": subject_id, "source_id": source_id})
    return {child["title"]: root["title"] for root in outline["units"] for child in root["children"]}


def passages(client: TestClient, subject_id: str, source_id: str) -> list[dict[str, Any]]:
    return [
        passage
        for leaf in outline_leaves(client, subject_id, source_id)
        for passage in call(client, "get_unit", {"subject_id": subject_id, "unit_id": leaf["unit_id"], "format": "passages"})[
            "passages"
        ]
    ]


def run_worker(raw_path: Path, out_path: Path, params: dict[str, Any]) -> list[dict[str, Any]]:
    worker = WorkerProcess(PLUGIN, "worker/ingest.py")
    request = {"raw_path": str(raw_path), "source": {"title": "Notes"}, "params": params, "out_path": str(out_path)}
    try:
        worker.call("ingest", request, TIMEOUT_S)
    finally:
        worker.close()
    return [json.loads(line) for line in out_path.read_text(encoding="utf-8").splitlines()]


def test_toc_pdf_units_and_first_pages(client: TestClient) -> None:
    subject_id, source_id = add_pdf(client, "es-quijote-toc.pdf")
    oracle = expected("es-quijote-toc-pdf.json")
    leaves = outline_leaves(client, subject_id, source_id)
    assert [leaf["title"] for leaf in leaves] == oracle["leaf_titles"]
    assert parents(client, subject_id, source_id) == oracle["parents"]
    assert {leaf["title"]: leaf["locator_start"]["page"] for leaf in leaves} == oracle["leaf_first_page"]
    assert all(leaf["locator_start"]["page_label"] for leaf in leaves)
    report = call(client, "get_ingest_report", {"subject_id": subject_id, "source_id": source_id})
    assert (report["ingestor"], report["structure_origin"]) == ("pdf", "toc")


def test_headings_pdf_units_from_headings(client: TestClient) -> None:
    subject_id, source_id = add_pdf(client, "es-quijote-headings.pdf")
    oracle = expected("es-quijote-headings-pdf.json")
    assert [leaf["title"] for leaf in outline_leaves(client, subject_id, source_id)] == oracle["leaf_titles"]
    assert parents(client, subject_id, source_id) == oracle["parents"]
    report = call(client, "get_ingest_report", {"subject_id": subject_id, "source_id": source_id})
    assert report["structure_origin"] == "heading"


def test_scanned_page_gets_ocr_and_is_in_report(client: TestClient) -> None:
    subject_id, source_id = add_pdf(client, "es-quijote-scanned.pdf")
    report = call(client, "get_ingest_report", {"subject_id": subject_id, "source_id": source_id})
    assert (report["pages_without_text"], report["pages_with_ocr"]) == ([2], [2])
    second = [p for p in passages(client, subject_id, source_id) if 2 in (p["locator"]["page"], p["locator"].get("page_end"))]
    assert second and all(passage["ocr"] for passage in second)
    assert len(" ".join(passage["text"] for passage in second)) > 100


def test_a4_scan_gets_ocr_inside_the_worker_memory_limit(client: TestClient, tmp_path: Path) -> None:
    text = pymupdf.open()
    sheet = text.new_page(width=595, height=842)
    sheet.insert_textbox((50, 50, 545, 790), "The tide turns at noon and the ship waits. " * 60, fontsize=12)
    scan = pymupdf.open()
    page = scan.new_page(width=595, height=842)
    page.insert_image(page.rect, pixmap=sheet.get_pixmap(dpi=200))
    scan.save(tmp_path / "scan.pdf")
    subject_id = new_subject(client)
    body = {"subject_id": subject_id, "file_path": str(tmp_path / "scan.pdf"), "type": "pdf", "language": "en", "title": "Scan"}
    answer = call(client, "add_source", body)
    job = wait_job(client, answer["job_id"])
    assert job["state"] == "done", job
    found = passages(client, subject_id, answer["source_id"])
    assert found and all(passage["ocr"] for passage in found)
    assert "tide" in found[0]["text"]


def test_pdf_without_headings_is_a_page_range(tmp_path: Path) -> None:
    doc = pymupdf.open()
    doc.new_page().insert_textbox((60, 60, 540, 400), "The wind turns to the west after noon. " * 5, fontsize=11)
    doc.save(tmp_path / "plain.pdf")
    lines = run_worker(tmp_path / "plain.pdf", tmp_path / "out.jsonl", {})
    assert [(line["title"], line["structure_origin"]) for line in lines if line["kind"] == "unit"] == [("Notes", "page_range")]


def test_passage_over_page_break_has_page_end(client: TestClient) -> None:
    subject_id, source_id = add_pdf(client, "es-quijote-toc.pdf")
    found = passages(client, subject_id, source_id)
    crossing = [p for p in found if "page_end" in p["locator"]]
    assert crossing and all(p["locator"]["page_end"] == p["locator"]["page"] + 1 for p in crossing[:1])
    assert any("el famoso Feliciano de Silva" in " ".join(p["text"].split()) for p in crossing)


def test_pipeline_passes_the_text_layer_of_the_subject(client: TestClient, test_settings: Settings, tmp_path: Path) -> None:
    layer = tmp_path / "layer.md"
    layer.write_text("<!-- p.3 impressa=17 -->\nThe tide turns at noon.\n", encoding="utf-8")
    subject_id = new_subject(client)
    sha256 = hashlib.sha256((CORPUS / "es-quijote-toc.pdf").read_bytes()).hexdigest()
    with sqlite3.connect(database_path(test_settings.home, subject_id)) as conn:
        conn.execute(
            "INSERT INTO param (key, value_json, changed_at) VALUES (?, ?, ?)",
            (f"corpus.text_layer.{sha256}", json.dumps(str(layer)), "2026-12-07T00:00:00+00:00"),
        )
    body = {"subject_id": subject_id, "file_path": str(CORPUS / "es-quijote-toc.pdf"), "type": "pdf", "language": "es", "title": "t"}
    answer = call(client, "add_source", body)
    assert wait_job(client, answer["job_id"])["state"] == "done"
    texts = [passage["text"] for passage in passages(client, subject_id, answer["source_id"])]
    assert texts == ["The tide turns at noon."]


def test_ready_text_layer_with_page_marks(tmp_path: Path) -> None:
    doc = pymupdf.open()
    for _ in range(3):
        doc.new_page()
    doc.save(tmp_path / "blank.pdf")
    layer = tmp_path / "layer.md"
    layer.write_text("# COD\n\n<!-- p.1 -->\n\n<!-- p.3 impressa=17 -->\nThe tide turns at noon.\n", encoding="utf-8")
    lines = run_worker(tmp_path / "blank.pdf", tmp_path / "out.jsonl", {"text_layer_path": str(layer)})
    found = [line for line in lines if line["kind"] == "passage"]
    assert [(p["text"], p["locator"]["page"], p["locator"]["page_label"], p["ocr"]) for p in found] == [
        ("The tide turns at noon.", 3, "17", False)
    ]
    assert [line for line in lines if line["kind"] == "warning"] == []


def test_twenty_scanned_pages_get_ocr_inside_the_worker_memory_limit(tmp_path: Path) -> None:
    source = pymupdf.open(CORPUS / "es-quijote-toc.pdf")
    scan = pymupdf.open()
    for index in range(SCANNED_PAGES):
        page = scan.new_page(width=595, height=842)
        top = pymupdf.Rect(0, 0, source[index].rect.width, source[index].rect.height * SCANNED_PAGE_SHARE)
        area = pymupdf.Rect(0, 0, 595, 842 * SCANNED_PAGE_SHARE)
        page.insert_image(area, pixmap=source[index].get_pixmap(dpi=200, clip=top))
    scan.save(tmp_path / "scan.pdf")
    request = {"raw_path": str(tmp_path / "scan.pdf"), "source": {"title": "Scan"}, "params": {}, "out_path": str(tmp_path / "out.jsonl")}
    worker = start_limited(PLUGIN, "worker/ingest.py", MEMORY_LIMIT_BYTES)
    try:
        worker.call("ingest", request, TIMEOUT_S)
    finally:
        worker.close()
    lines = [json.loads(line) for line in (tmp_path / "out.jsonl").read_text(encoding="utf-8").splitlines()]
    read = {line["locator"]["page"] for line in lines if line["kind"] == "passage" and line["ocr"]}
    assert read == set(range(1, SCANNED_PAGES + 1))
