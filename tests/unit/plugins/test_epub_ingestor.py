import json
from collections.abc import Iterator
from pathlib import Path

import pytest
from ebooklib import epub

from organon.plugins.index_file import BUILTIN_FOLDER, REPOSITORY_ROOT
from organon.plugins.worker_process import WorkerProcess

PLUGIN = REPOSITORY_ROOT / BUILTIN_FOLDER / "epub"
FIXTURE = PLUGIN / "fixtures" / "files" / "weather.epub"
TIMEOUT_S = 60.0


@pytest.fixture
def worker() -> Iterator[WorkerProcess]:
    process = WorkerProcess(PLUGIN, "worker/ingest.py")
    yield process
    process.close()


def ingest(worker: WorkerProcess, raw_path: Path, out_path: Path) -> list[dict]:
    request = {"raw_path": str(raw_path), "source": {"title": "Book"}, "params": {}, "out_path": str(out_path)}
    reply = worker.call("ingest", request, TIMEOUT_S)
    lines = [json.loads(line) for line in out_path.read_text(encoding="utf-8").splitlines()]
    assert reply == {"lines": len(lines), "ingestor_version": "1.0.0"}
    return lines


def of_kind(lines: list[dict], kind: str) -> list[dict]:
    return [line for line in lines if line["kind"] == kind]


def book(path: Path, chapters: list[str], toc: list[epub.Link]) -> Path:
    document = epub.EpubBook()
    document.set_identifier("test")
    document.set_title("Test")
    document.set_language("en")
    items = []
    for number, body in enumerate(chapters, start=1):
        item = epub.EpubHtml(title=f"c{number}", file_name=f"c{number}.xhtml")
        item.content = body
        document.add_item(item)
        items.append(item)
    document.toc = tuple(toc)
    document.add_item(epub.EpubNcx())
    document.add_item(epub.EpubNav())
    document.spine = items
    epub.write_epub(str(path), document)
    return path


def test_nav_gives_units_and_levels(worker: WorkerProcess, tmp_path: Path) -> None:
    units = of_kind(ingest(worker, FIXTURE, tmp_path / "out.jsonl"), "unit")
    assert [(u["title"], u["parent_ref"], u["structure_origin"]) for u in units] == [
        ("Wind", None, "toc"),
        ("Rain", None, "toc"),
    ]


def test_spine_locator(worker: WorkerProcess, tmp_path: Path) -> None:
    passages = of_kind(ingest(worker, FIXTURE, tmp_path / "out.jsonl"), "passage")
    assert [p["locator"]["spine"] for p in passages] == [1, 2]
    second = passages[1]
    assert second["text"] == "Rain is water that falls from a cloud."
    assert second["locator"]["char_start"] == len("# Rain\n\n")
    assert second["locator"]["char_end"] == len("# Rain\n\n") + len(second["text"])


def test_anchors_size_of_passages_and_tables(worker: WorkerProcess, tmp_path: Path) -> None:
    long = " ".join(["word"] * 149) + " end."
    body = (
        f'<div id="a"><p>{" ".join([long] * 4)}</p></div><p id="b">short</p><p>also short</p>'
        "<table><tr><th>x</th></tr><tr><td>1</td></tr></table>"
    )
    path = book(tmp_path / "b.epub", [body], [epub.Link("c1.xhtml#a", "A", "a"), epub.Link("c1.xhtml#b", "B", "b")])
    lines = ingest(worker, path, tmp_path / "out.jsonl")
    refs = {unit["title"]: unit["ref"] for unit in of_kind(lines, "unit")}
    passages = of_kind(lines, "passage")
    assert [len(p["text"].split()) for p in passages if p["unit_ref"] == refs["A"]] == [300, 300]
    [tail] = [p["text"] for p in passages if p["unit_ref"] == refs["B"]]
    assert tail == "short\n\nalso short\n\n| x |\n|---|\n| 1 |"


def test_without_navigation_each_spine_item_is_a_unit(worker: WorkerProcess, tmp_path: Path) -> None:
    path = book(tmp_path / "b.epub", ["<h2>First</h2><p>one</p>", "<p>two</p>"], [])
    units = of_kind(ingest(worker, path, tmp_path / "out.jsonl"), "unit")
    assert [(u["title"], u["structure_origin"]) for u in units] == [("First", "heading"), ("Book", "heading")]


def test_fixture_gives_its_expected_lines(worker: WorkerProcess, tmp_path: Path) -> None:
    expected = PLUGIN / "fixtures" / "expected" / "weather.epub.jsonl"
    request = {"raw_path": str(PLUGIN / "fixtures" / "files" / "weather.epub"), "source": {"title": "Weather"}, "params": {}}
    worker.call("ingest", {**request, "out_path": str(tmp_path / "out.jsonl")}, TIMEOUT_S)
    assert (tmp_path / "out.jsonl").read_text(encoding="utf-8") == expected.read_text(encoding="utf-8")
