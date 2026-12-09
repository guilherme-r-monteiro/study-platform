import json
from collections.abc import Callable
from pathlib import Path

from docling_stubs import stub_document
from organon.plugins.index_file import BUILTIN_FOLDER, REPOSITORY_ROOT

FIXTURES = REPOSITORY_ROOT / BUILTIN_FOLDER / "pdf-docling" / "fixtures"
Mapped = Callable[..., list[dict]]


def heading(page: int, text: str, level: int = 1) -> dict:
    return {"label": "section_header", "page": page, "text": text, "level": level}


def paragraph(page: int, text: str) -> dict:
    return {"label": "text", "page": page, "text": text}


def of_kind(lines: list[dict], kind: str) -> list[dict]:
    return [line for line in lines if line["kind"] == kind]


def passage_text(lines: list[dict]) -> str:
    return "\n\n".join(line["text"] for line in of_kind(lines, "passage"))


def test_formula_item_becomes_latex_block(mapped: Mapped) -> None:
    lines = mapped([heading(1, "1 Energía"), {"label": "formula", "page": 1, "text": "E = mc^2"}], pages=1)
    assert "$$E = mc^2$$" in passage_text(lines)


def test_docling_latex_spacing_is_tightened(mapped: Mapped) -> None:
    spaced = r"\int _ { 0 } ^ { 1 } x ^ { 2 } \, d x = \frac { 1 } { 3 } + \alpha b"
    lines = mapped([{"label": "formula", "page": 1, "text": spaced}], pages=1)
    assert passage_text(lines) == r"$$\int_{0}^{1} x^{2} \, dx = \frac{1}{3} + \alpha b$$"


def test_inline_formula_stays_in_its_paragraph(mapped: Mapped) -> None:
    group = "#/groups/0"
    items = [
        {"label": "text", "page": 1, "text": "The mass", "parent": group},
        {"label": "formula", "page": 1, "text": "m", "parent": group},
        {"label": "text", "page": 1, "text": "is small.", "parent": group},
    ]
    assert passage_text(mapped(items, pages=1, inline_groups=(group,))) == "The mass $m$ is small."


def test_formula_without_latex_gives_warning(mapped: Mapped) -> None:
    lines = mapped([paragraph(1, "a"), {"label": "formula", "page": 2, "text": ""}])
    warnings = of_kind(lines, "warning")
    assert [(w["code"], w["locator"]) for w in warnings if w["code"] == "formula_failed"] == [
        ("formula_failed", {"page": 2})
    ]


def test_picture_becomes_figure_line_in_its_leaf(mapped: Mapped, tmp_path: Path) -> None:
    items = [
        heading(1, "One"),
        paragraph(1, "first page"),
        heading(2, "Two"),
        paragraph(2, "second page"),
        {"label": "picture", "page": 2, "region": [100.0, 200.0, 400.0, 300.0], "caption": "Figure 1. Boxes"},
    ]
    lines = mapped(items)
    second = next(unit for unit in of_kind(lines, "unit") if unit["title"] == "Two")
    assert of_kind(lines, "figure") == [
        {
            "kind": "figure",
            "unit_ref": second["ref"],
            "file": "figures/1.png",
            "page": 2,
            "region": [100.0, 200.0, 400.0, 300.0],
            "caption": "Figure 1. Boxes",
        }
    ]
    assert (tmp_path / "figures" / "1.png").is_file()


def test_table_item_becomes_markdown_table(mapped: Mapped) -> None:
    table = "| a | b |\n|---|---|\n| 1 | 2 |"
    lines = mapped([{"label": "table", "page": 1, "markdown": table}], pages=1)
    assert passage_text(lines) == table


def test_outline_wins_over_section_headers(mapped: Mapped) -> None:
    items = [heading(1, "Chapter 1"), paragraph(1, "text"), heading(1, "A side note"), paragraph(2, "more")]
    lines = mapped(items, toc=((1, "Chapter 1", 1), (1, "Chapter 2", 2)))
    units = of_kind(lines, "unit")
    assert [(unit["title"], unit["structure_origin"]) for unit in units] == [("Chapter 1", "toc"), ("Chapter 2", "toc")]
    assert "A side note" in passage_text(lines)


def test_stub_fixture_gives_the_expected_lines(convert, tmp_path: Path, stub_conversion: dict) -> None:
    document = stub_document(stub_conversion["items"], stub_conversion["pages"])
    lines = convert.to_lines(document, "formula", [], {}, tmp_path)
    expected = (FIXTURES / "expected" / "formula.pdf.jsonl").read_text(encoding="utf-8").splitlines()
    assert lines == [json.loads(line) for line in expected]
