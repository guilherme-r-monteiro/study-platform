import re
import sys
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from organon_worker import WorkerMethodError, register
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE, PP_PLACEHOLDER
from pptx.shapes.base import BaseShape
from pptx.slide import Slide

NUMBERED_TITLE = re.compile(r"^\d+\.\d+")
HEADING_ORIGIN = "heading"
UNREADABLE = "unreadable_file"
INTRO_SUFFIX = ".0"
MARKUP_COMPATIBILITY = "{http://schemas.openxmlformats.org/markup-compatibility/2006}"
ROW_BAND_EMU = 200000
INDENT = "  "
SKIPPED_PLACEHOLDERS = (PP_PLACEHOLDER.SLIDE_NUMBER, PP_PLACEHOLDER.FOOTER, PP_PLACEHOLDER.DATE)

Line = dict[str, object]


@dataclass(frozen=True)
class SlideText:
    number: int
    title: str
    text: str


@dataclass
class Unit:
    ref: str
    title: str
    first: SlideText
    slides: list[SlideText] = field(default_factory=list)
    children: list["Unit"] = field(default_factory=list)


def _unwrap_alternate_content(slide: Slide) -> None:
    for wrapper in list(slide.shapes._spTree.iter(f"{MARKUP_COMPATIBILITY}AlternateContent")):
        branch = wrapper.find(f"{MARKUP_COMPATIBILITY}Choice")
        if branch is None or not len(branch):
            branch = wrapper.find(f"{MARKUP_COMPATIBILITY}Fallback")
        parent = wrapper.getparent()
        if branch is None or parent is None:
            continue
        position = parent.index(wrapper)
        for offset, child in enumerate(list(branch)):
            parent.insert(position + offset, child)
        parent.remove(wrapper)


def _flat(shapes: Iterable[BaseShape]) -> Iterator[BaseShape]:
    for shape in shapes:
        if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
            yield from _flat(shape.shapes)
        else:
            yield shape


def _reading_order(shape: BaseShape) -> tuple[int, int]:
    return (shape.top or 0) // ROW_BAND_EMU, shape.left or 0


def _bullets(paragraphs: Iterable[object]) -> list[str]:
    return [
        f"{INDENT * p.level}- {' '.join(p.text.split())}"
        for p in paragraphs
        if p.text.strip()
    ]


def _cell(text: str) -> str:
    return " ".join(text.split()).replace("|", "\\|")


def _table(rows: list[list[str]]) -> str:
    lines = ["| " + " | ".join(_cell(value) for value in row) + " |" for row in rows]
    return "\n".join([lines[0], "|" + "---|" * len(rows[0]), *lines[1:]])


def _shape_block(shape: BaseShape) -> str:
    if shape.is_placeholder and shape.placeholder_format.type in SKIPPED_PLACEHOLDERS:
        return ""
    if getattr(shape, "has_table", False):
        return _table([[cell.text for cell in row.cells] for row in shape.table.rows])
    if shape.has_text_frame:
        return "\n".join(_bullets(shape.text_frame.paragraphs))
    return ""


def _joined(blocks: list[str]) -> str:
    text = ""
    for block in filter(None, blocks):
        both_lists = text.rsplit("\n", 1)[-1].lstrip().startswith("- ") and block.startswith("- ")
        text = block if not text else text + ("\n" if both_lists else "\n\n") + block
    return text


def _slide_text(number: int, slide: Slide) -> SlideText:
    _unwrap_alternate_content(slide)
    title_shape = slide.shapes.title
    title = " ".join(title_shape.text.split()) if title_shape is not None else ""
    body = [
        shape
        for shape in _flat(slide.shapes)
        if title_shape is None or shape.shape_id != title_shape.shape_id
    ]
    blocks = [_shape_block(shape) for shape in sorted(body, key=_reading_order)]
    notes = slide.notes_slide.notes_text_frame if slide.has_notes_slide else None
    if notes is not None:
        blocks.append("\n".join(_bullets(notes.paragraphs)))
    return SlideText(number, title, _joined(blocks))


def _read(raw_path: str) -> list[SlideText]:
    try:
        slides = Presentation(raw_path).slides
        return [_slide_text(number, slide) for number, slide in enumerate(slides, start=1)]
    except Exception as error:
        raise WorkerMethodError(UNREADABLE, f"{type(error).__name__}: {error}") from error


def _is_numbered(title: str, patterns: list[re.Pattern[str]]) -> bool:
    return bool(NUMBERED_TITLE.match(title)) or any(p.fullmatch(title) for p in patterns)


def _units(slides: list[SlideText], source_title: str, patterns: list[re.Pattern[str]]) -> list[Unit]:
    roots: list[Unit] = []
    current: Unit | None = None
    for slide in slides:
        if current is None or slide.title:
            current = Unit(f"u{slide.number}", slide.title or source_title, slide)
            nested = bool(roots) and _is_numbered(slide.title, patterns)
            (roots[-1].children if nested else roots).append(current)
        current.slides.append(slide)
    return roots


def _locator(slide: SlideText) -> Line:
    return {
        "page": slide.number,
        "page_label": f"slide {slide.number}",
        "char_start": 0,
        "char_end": len(slide.text),
    }


def _with_intro(unit: Unit) -> list[Unit]:
    if not any(slide.text for slide in unit.slides):
        return unit.children
    intro = Unit(unit.ref + INTRO_SUFFIX, unit.title, unit.first, unit.slides)
    return [intro, *unit.children]


def _last_slide(unit: Unit) -> SlideText:
    return _last_slide(unit.children[-1]) if unit.children else unit.slides[-1]


def _passages(unit: Unit) -> list[Line]:
    filled = [slide for slide in unit.slides if slide.text]
    return [
        {
            "kind": "passage",
            "unit_ref": unit.ref,
            "ordinal": ordinal,
            "text": slide.text,
            "locator": _locator(slide),
            "ocr": False,
        }
        for ordinal, slide in enumerate(filled)
    ]


def _output(units: list[Unit], parent_ref: str | None) -> list[Line]:
    lines: list[Line] = []
    for ordinal, unit in enumerate(units):
        lines.append(
            {
                "kind": "unit",
                "ref": unit.ref,
                "parent_ref": parent_ref,
                "ordinal": ordinal,
                "title": unit.title,
                "structure_origin": HEADING_ORIGIN,
                "locator_start": _locator(unit.first),
                "locator_end": _locator(_last_slide(unit)),
            }
        )
        lines.extend(_output(_with_intro(unit), unit.ref) if unit.children else _passages(unit))
    return lines


def INGEST(params: dict[str, object]) -> list[Line]:
    patterns = [
        re.compile(str(p))
        for p in (params.get("params") or {}).get("numbering_patterns") or []
    ]
    source_title = str((params.get("source") or {}).get("title") or "")
    slides = _read(str(params["raw_path"]))
    return _output(_units(slides, source_title, patterns), None)


register("ingest", INGEST)
