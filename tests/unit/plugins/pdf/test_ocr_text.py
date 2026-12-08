import subprocess

import ocr
import pytest

from organon.plugins.index_file import REPOSITORY_ROOT

SCANNED = REPOSITORY_ROOT / "tests" / "fixtures" / "corpus" / "es-quijote-scanned.pdf"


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
