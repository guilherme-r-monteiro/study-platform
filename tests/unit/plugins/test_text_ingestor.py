import json
from collections.abc import Iterator
from pathlib import Path

import pytest

from organon.plugins.index_file import BUILTIN_FOLDER, REPOSITORY_ROOT
from organon.plugins.worker_process import WorkerProcess

PLUGIN = REPOSITORY_ROOT / BUILTIN_FOLDER / "text"
FIXTURE = PLUGIN / "fixtures" / "files" / "two-headings.md"
EXPECTED = PLUGIN / "fixtures" / "expected" / "two-headings.md.jsonl"
TIMEOUT_S = 30.0


@pytest.fixture
def worker() -> Iterator[WorkerProcess]:
    process = WorkerProcess(PLUGIN, "worker/ingest.py")
    yield process
    process.close()


def ingest(worker: WorkerProcess, raw_path: Path, out_path: Path, params: dict | None = None) -> list[dict]:
    request = {"raw_path": str(raw_path), "source": {"title": "Notes"}, "params": params or {}, "out_path": str(out_path)}
    reply = worker.call("ingest", request, TIMEOUT_S)
    lines = [json.loads(line) for line in out_path.read_text(encoding="utf-8").splitlines()]
    assert reply == {"lines": len(lines), "ingestor_version": "1.0.0"}
    return lines


def read_lines(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def test_markdown_headings_and_line_locators(worker: WorkerProcess, tmp_path: Path) -> None:
    assert ingest(worker, FIXTURE, tmp_path / "out.jsonl") == read_lines(EXPECTED)


def test_numbering_patterns_bom_and_plain_text(worker: WorkerProcess, tmp_path: Path) -> None:
    numbered = tmp_path / "law.txt"
    numbered.write_bytes("﻿Article 1\n\nAll ships keep a lookout.\n\nArticle 2\n\nAll ships keep a log.\n".encode())
    lines = ingest(worker, numbered, tmp_path / "law.jsonl", {"numbering_patterns": [r"Article \d+"]})
    assert [(line["title"], line["structure_origin"]) for line in lines if line["kind"] == "unit"] == [
        ("Article 1", "heading"),
        ("Article 2", "heading"),
    ]
    plain = tmp_path / "plain.txt"
    plain.write_text("One paragraph.\n\nAnother paragraph.\n", encoding="utf-8")
    plain_lines = ingest(worker, plain, tmp_path / "plain.jsonl")
    assert [line["kind"] for line in plain_lines] == ["unit", "passage", "passage"]
    assert (plain_lines[0]["title"], plain_lines[0]["structure_origin"]) == ("Notes", "page_range")
