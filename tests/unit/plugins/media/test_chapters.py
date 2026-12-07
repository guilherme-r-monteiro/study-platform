from pathlib import Path
from types import SimpleNamespace

import chapters
import pytest

from organon.speech.transcriber import Segment


def test_chapters_become_units(monkeypatch: pytest.MonkeyPatch) -> None:
    marks = [SimpleNamespace(start=0.0, title="One"), SimpleNamespace(start=40.0, title="Two"),
             SimpleNamespace(start=80.0, title="Three")]
    fake = SimpleNamespace(chapters=marks, info=SimpleNamespace(length=120.0))
    monkeypatch.setattr(chapters, "MP4", lambda path: fake)
    segments = [Segment(i * 20.0, (i + 1) * 20.0, f"s{i}") for i in range(6)]
    found = chapters.read_chapters(Path("book.m4a"))
    lines = chapters.chapter_lines(found, segments)
    units = [line for line in lines if line["kind"] == "unit"]
    assert [(u["title"], u["structure_origin"]) for u in units] == [
        ("One", "media_chapter"), ("Two", "media_chapter"), ("Three", "media_chapter")]
    assert [(u["locator_start"]["start_s"], u["locator_end"]["end_s"]) for u in units] == [
        (0.0, 40.0), (40.0, 80.0), (80.0, 120.0)]
    assert [line["unit_ref"] for line in lines if line["kind"] == "passage"] == ["u0", "u1", "u2"]


def test_other_formats_have_no_chapters() -> None:
    assert chapters.read_chapters(Path("talk.mp3")) == []
