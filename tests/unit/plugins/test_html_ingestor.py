import json
from collections.abc import Iterator
from pathlib import Path

import pytest

from organon.plugins.index_file import BUILTIN_FOLDER, REPOSITORY_ROOT
from organon.plugins.worker_process import WorkerProcess

PLUGIN = REPOSITORY_ROOT / BUILTIN_FOLDER / "html"
FIXTURE = PLUGIN / "fixtures" / "files" / "tides.html"
TIMEOUT_S = 60.0


@pytest.fixture
def worker() -> Iterator[WorkerProcess]:
    process = WorkerProcess(PLUGIN, "worker/ingest.py")
    yield process
    process.close()


def ingest(worker: WorkerProcess, raw_path: Path, out_path: Path) -> list[dict]:
    request = {"raw_path": str(raw_path), "source": {"title": "Page"}, "params": {}, "out_path": str(out_path)}
    reply = worker.call("ingest", request, TIMEOUT_S)
    lines = [json.loads(line) for line in out_path.read_text(encoding="utf-8").splitlines()]
    assert reply == {"lines": len(lines), "ingestor_version": "1.0.0"}
    return lines


def of_kind(lines: list[dict], kind: str) -> list[dict]:
    return [line for line in lines if line["kind"] == kind]


def test_headings_give_tree_and_heading_path(worker: WorkerProcess, tmp_path: Path) -> None:
    lines = ingest(worker, FIXTURE, tmp_path / "out.jsonl")
    units = of_kind(lines, "unit")
    root = units[0]["ref"]
    assert [(u["title"], u["parent_ref"], u["structure_origin"]) for u in units] == [
        ("Tides", None, "heading"),
        ("Spring tide", root, "heading"),
        ("Neap tide", root, "heading"),
    ]
    passages = of_kind(lines, "passage")
    assert [p["locator"]["heading_path"] for p in passages] == [["Tides", "Spring tide"], ["Tides", "Neap tide"]]
    assert "| Phase | Range |" in passages[0]["text"]
    assert passages[0]["locator"]["char_start"] < passages[0]["locator"]["char_end"] < passages[1]["locator"]["char_start"]


def test_boilerplate_is_removed(worker: WorkerProcess, tmp_path: Path) -> None:
    texts = " ".join(p["text"] for p in of_kind(ingest(worker, FIXTURE, tmp_path / "out.jsonl"), "passage"))
    assert "sun and the moon" in texts
    for boilerplate in ("Site home", "Contact menu", "Legal footer"):
        assert boilerplate not in texts


def test_page_without_headings_is_one_range(worker: WorkerProcess, tmp_path: Path) -> None:
    page = tmp_path / "flat.html"
    page.write_text("<html><body><p>Only one paragraph of plain text on this page.</p></body></html>", encoding="utf-8")
    lines = ingest(worker, page, tmp_path / "out.jsonl")
    assert [(u["title"], u["structure_origin"]) for u in of_kind(lines, "unit")] == [("Page", "page_range")]


def test_outline_module_is_the_same_as_in_the_epub_plugin() -> None:
    epub_copy = PLUGIN.parent / "epub" / "worker" / "outline.py"
    assert (PLUGIN / "worker" / "outline.py").read_bytes() == epub_copy.read_bytes()


def test_fixture_gives_its_expected_lines(worker: WorkerProcess, tmp_path: Path) -> None:
    expected = PLUGIN / "fixtures" / "expected" / "tides.html.jsonl"
    request = {"raw_path": str(PLUGIN / "fixtures" / "files" / "tides.html"), "source": {"title": "Tides"}, "params": {}}
    worker.call("ingest", {**request, "out_path": str(tmp_path / "out.jsonl")}, TIMEOUT_S)
    assert (tmp_path / "out.jsonl").read_text(encoding="utf-8") == expected.read_text(encoding="utf-8")
