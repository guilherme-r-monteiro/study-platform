from dataclasses import dataclass
from pathlib import Path

from mutagen import MutagenError
from mutagen.mp4 import MP4
from passages import build_passages, passage_lines, unit_line

from organon.speech.transcriber import Segment

MP4_SUFFIXES = (".mp4", ".m4a", ".m4b", ".mov")
CHAPTER_ORIGIN = "media_chapter"
UNTITLED = "Chapter {number}"


@dataclass(frozen=True)
class Chapter:
    title: str
    start_s: float
    end_s: float


def read_chapters(path: Path) -> list[Chapter]:
    if path.suffix.lower() not in MP4_SUFFIXES:
        return []
    try:
        media = MP4(path)
    except MutagenError:
        return []
    marks = list(media.chapters or [])
    ends = [*(mark.start for mark in marks[1:]), media.info.length]
    return [
        Chapter(mark.title or UNTITLED.format(number=number), float(mark.start), float(end))
        for number, (mark, end) in enumerate(zip(marks, ends), start=1)
    ]


def _chapter_index(chapters: list[Chapter], segment: Segment) -> int:
    middle = (segment.start_s + segment.end_s) / 2
    return max((i for i, chapter in enumerate(chapters) if chapter.start_s <= middle), default=0)


def chapter_lines(chapters: list[Chapter], segments: list[Segment]) -> list[dict[str, object]]:
    indexed = [(_chapter_index(chapters, segment), segment) for segment in segments]
    lines: list[dict[str, object]] = []
    for index, chapter in enumerate(chapters):
        passages = build_passages([segment for found, segment in indexed if found == index])
        if not passages:
            continue
        ref = f"u{index}"
        end_s = max(chapter.end_s, passages[-1].end_s)
        lines.append(unit_line(ref, index, chapter.title, CHAPTER_ORIGIN, chapter.start_s, end_s))
        lines.extend(passage_lines(ref, passages))
    return lines
