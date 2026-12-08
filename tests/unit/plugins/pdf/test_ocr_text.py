import subprocess
from collections import Counter

from pathlib import Path

import ocr
import pymupdf
import pytest

from organon.plugins.index_file import REPOSITORY_ROOT

SCANNED = REPOSITORY_ROOT / "tests" / "fixtures" / "corpus" / "es-quijote-scanned.pdf"
LINES = (
    "The cargo of 1,250 tons left at 10.45 hours with a small list.",
    "See rules 11.1 and 111-117 in the manual; it is 3.14 or 1/11 only.",
    "William will fill the little bill until all illicit lilies mill in July.",
)


def read_without_spacing(path: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    with monkeypatch.context() as patch:
        patch.setattr(ocr, "_word_gaps", lambda image, box: [])
        return ocr._recognize(str(path), 1)


def correct_words(text: str) -> int:
    found = Counter(text.split())
    return sum((found & Counter(" ".join(LINES).split())).values())


def test_scanned_page_keeps_the_spaces_between_words() -> None:
    text = " ".join(ocr._recognize(str(SCANNED), 2).split())
    assert "llegaba a leer aquellos requiebros y cartas de desaf" in text
    assert "cielos que de vuestra divinidad divinamente con las estrellas os" in text
    assert "no dejar" in text and "el rostro y todo el cuerpo" in text


def test_ocr_reports_progress_after_each_batch(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[tuple[int, int]] = []

    def child(raw_path: str, page: int) -> subprocess.Popen[str]:
        return None

    monkeypatch.setattr(ocr, "_start_child", child)
    monkeypatch.setattr(ocr, "_child_text", lambda page, started: f"page {page}")
    found = ocr.run_ocr("book.pdf", [1, 2, 3, 4, 5], lambda done, total: seen.append((done, total)))
    assert seen == [(2, 5), (4, 5), (5, 5)]
    assert list(found) == [1, 2, 3, 4, 5]


def test_turned_page_gets_no_extra_spaces(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    source = pymupdf.open(SCANNED)[1]
    turned = pymupdf.open()
    page = turned.new_page(width=source.rect.width, height=source.rect.height)
    page.insert_image(page.rect, stream=source.get_pixmap(dpi=200).tobytes("png"), rotate=180)
    turned.save(tmp_path / "turned.pdf")
    unspaced = read_without_spacing(tmp_path / "turned.pdf", monkeypatch)
    assert len(ocr._recognize(str(tmp_path / "turned.pdf"), 1).split()) <= len(unspaced.split())


@pytest.mark.parametrize(("font", "size"), [("helv", 16), ("cour", 11), ("cour", 16)])
def test_numbers_and_correct_words_stay_whole(
    font: str, size: int, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    document = pymupdf.open()
    page = document.new_page()
    for row, line in enumerate(LINES):
        page.insert_text((40, 80 + row * size * 2.5), line, fontname=font, fontsize=size)
    document.save(tmp_path / "page.pdf")
    unspaced = read_without_spacing(tmp_path / "page.pdf", monkeypatch)
    spaced = ocr._recognize(str(tmp_path / "page.pdf"), 1)
    assert correct_words(spaced) >= correct_words(unspaced)
    for number in ("1,250", "10.45", "11.1"):
        assert (number in spaced) == (number in unspaced)
    if font == "helv":
        assert {"1,250", "10.45", "11.1"} <= set(spaced.split())


@pytest.mark.parametrize(
    ("before", "after", "expected"),
    [("a", "b", True), (",", "d", True), ("1", "0", False), (",", "2", False), (".", "4", False), ("t", ".", False)],
)
def test_spaces_go_only_before_a_letter(before: str, after: str, expected: bool) -> None:
    assert ocr._may_break(before, after) is expected
