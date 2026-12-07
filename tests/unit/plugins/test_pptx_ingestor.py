import json
from collections.abc import Iterator
from pathlib import Path

import pytest
from pptx import Presentation

from organon.plugins.index_file import BUILTIN_FOLDER, REPOSITORY_ROOT
from organon.plugins.worker_process import WorkerProcess

PLUGIN = REPOSITORY_ROOT / BUILTIN_FOLDER / "pptx"
TIMEOUT_S = 60.0
TITLE_ONLY, TITLE_AND_CONTENT, BLANK = 5, 1, 6


@pytest.fixture
def worker() -> Iterator[WorkerProcess]:
    process = WorkerProcess(PLUGIN, "worker/ingest.py")
    yield process
    process.close()


def ingest(worker: WorkerProcess, raw_path: Path, out_path: Path, params: dict | None = None) -> list[dict]:
    request = {"raw_path": str(raw_path), "source": {"title": "Deck"}, "params": params or {}, "out_path": str(out_path)}
    reply = worker.call("ingest", request, TIMEOUT_S)
    lines = [json.loads(line) for line in out_path.read_text(encoding="utf-8").splitlines()]
    assert reply == {"lines": len(lines), "ingestor_version": "1.0.0"}
    return lines


def deck(path: Path, slides: list[tuple[str | None, str | None]]) -> Path:
    presentation = Presentation()
    for title, body in slides:
        layout = BLANK if title is None else TITLE_ONLY if body is None else TITLE_AND_CONTENT
        slide = presentation.slides.add_slide(presentation.slide_layouts[layout])
        if title is None:
            slide.shapes.add_textbox(0, 0, 100000, 100000).text_frame.text = body or ""
            continue
        slide.shapes.title.text = title
        if body is not None:
            slide.placeholders[1].text_frame.text = body
    presentation.save(str(path))
    return path


def of_kind(lines: list[dict], kind: str) -> list[dict]:
    return [line for line in lines if line["kind"] == kind]


def tree(lines: list[dict]) -> list[tuple[str, str | None]]:
    titles = {unit["ref"]: unit["title"] for unit in of_kind(lines, "unit")}
    return [(unit["title"], titles.get(unit["parent_ref"])) for unit in of_kind(lines, "unit")]


def test_numbered_titles_nest_under_chapter_slide(worker: WorkerProcess, tmp_path: Path) -> None:
    path = deck(tmp_path / "d.pptx", [("Capítulo 1", None), ("1.1", "first"), ("1.2", "second")])
    lines = ingest(worker, path, tmp_path / "out.jsonl")
    assert tree(lines) == [("Capítulo 1", None), ("1.1", "Capítulo 1"), ("1.2", "Capítulo 1")]
    assert {unit["structure_origin"] for unit in of_kind(lines, "unit")} == {"heading"}
    patterns = deck(tmp_path / "p.pptx", [("Rules", "intro"), ("Article 1", "lookout")])
    nested = ingest(worker, patterns, tmp_path / "p.jsonl", {"numbering_patterns": [r"Article \d+"]})
    assert tree(nested) == [("Rules", None), ("Rules", "Rules"), ("Article 1", "Rules")]


def test_slide_without_title_joins_previous_unit(worker: WorkerProcess, tmp_path: Path) -> None:
    path = deck(tmp_path / "d.pptx", [("Knots", "bowline"), (None, "clove hitch")])
    lines = ingest(worker, path, tmp_path / "out.jsonl")
    [unit] = of_kind(lines, "unit")
    assert [(p["unit_ref"], p["text"]) for p in of_kind(lines, "passage")] == [
        (unit["ref"], "- bowline"),
        (unit["ref"], "- clove hitch"),
    ]
    assert unit["locator_end"]["page"] == 2


def test_locator_is_slide_number(worker: WorkerProcess, tmp_path: Path) -> None:
    path = deck(tmp_path / "d.pptx", [("One", "a"), ("Two", "b"), ("Three", "c")])
    third = of_kind(ingest(worker, path, tmp_path / "out.jsonl"), "passage")[2]
    assert third["locator"] == {"page": 3, "page_label": "slide 3", "char_start": 0, "char_end": len("- c")}


def test_bullets_notes_and_tables_are_markdown(worker: WorkerProcess, tmp_path: Path) -> None:
    fixture = PLUGIN / "fixtures" / "files" / "knots.pptx"
    [passage] = of_kind(ingest(worker, fixture, tmp_path / "out.jsonl"), "passage")
    assert passage["text"] == "- A fixed loop\n  - Easy to untie\n- Show it with a rope."
    presentation = Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[TITLE_ONLY])
    slide.shapes.title.text = "Table"
    table = slide.shapes.add_table(2, 2, 0, 2000000, 4000000, 1000000).table
    for row, values in enumerate([("a", "b"), ("1", "2|3")]):
        for column, value in enumerate(values):
            table.cell(row, column).text = value
    presentation.save(str(tmp_path / "t.pptx"))
    [table_passage] = of_kind(ingest(worker, tmp_path / "t.pptx", tmp_path / "t.jsonl"), "passage")
    assert table_passage["text"] == "| a | b |\n|---|---|\n| 1 | 2\\|3 |"


def test_fixture_gives_its_expected_lines(worker: WorkerProcess, tmp_path: Path) -> None:
    expected = PLUGIN / "fixtures" / "expected" / "knots.pptx.jsonl"
    request = {"raw_path": str(PLUGIN / "fixtures" / "files" / "knots.pptx"), "source": {"title": "Knots"}, "params": {}}
    worker.call("ingest", {**request, "out_path": str(tmp_path / "out.jsonl")}, TIMEOUT_S)
    assert (tmp_path / "out.jsonl").read_text(encoding="utf-8") == expected.read_text(encoding="utf-8")
