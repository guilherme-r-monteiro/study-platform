import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from organon_worker import register

HEADING = re.compile(r"^(#{1,6})[ \t]+(.+?)(?:[ \t]+#+)?[ \t]*$")
FENCE = re.compile(r"^[ \t]*(```|~~~)")
SENTENCE_END = re.compile(r"(?<=[.!?…])\s+")
MAX_PASSAGE_TOKENS = 400
NUMBERED_LEVEL = 1
HEADING_ORIGIN = "heading"
NO_STRUCTURE_ORIGIN = "page_range"
INTRO_SUFFIX = ".0"

Line = dict[str, object]


@dataclass
class Section:
    ref: str
    title: str
    level: int
    line: int
    end: int
    parent: "Section | None" = None
    paragraphs: list[tuple[int, int, str]] = field(default_factory=list)
    children: list["Section"] = field(default_factory=list)


def _lines(raw_path: str) -> list[str]:
    return Path(raw_path).read_bytes().decode("utf-8-sig").splitlines()


def _heading(line: str, patterns: list[re.Pattern[str]]) -> tuple[int, str] | None:
    match = HEADING.match(line)
    if match:
        return len(match.group(1)), match.group(2).strip()
    stripped = line.strip()
    if stripped and any(pattern.fullmatch(stripped) for pattern in patterns):
        return NUMBERED_LEVEL, stripped
    return None


def _headings(
    lines: list[str], patterns: list[re.Pattern[str]]
) -> dict[int, tuple[int, str]]:
    found: dict[int, tuple[int, str]] = {}
    in_fence = False
    for number, line in enumerate(lines, start=1):
        if FENCE.match(line):
            in_fence = not in_fence
        heading = None if in_fence else _heading(line, patterns)
        if heading is not None:
            found[number] = heading
    return found


def _paragraphs(lines: list[str], first: int, last: int) -> list[tuple[int, int, str]]:
    paragraphs: list[tuple[int, int, str]] = []
    current: list[tuple[int, str]] = []
    for number in range(first, last + 2):
        text = lines[number - 1].rstrip() if number <= last else ""
        if text.strip():
            current.append((number, text))
        elif current:
            paragraphs.append(
                (
                    current[0][0],
                    current[-1][0],
                    "\n".join(t for _, t in current).strip(),
                )
            )
            current = []
    return paragraphs


def _pieces(text: str) -> list[str]:
    if len(text.split()) <= MAX_PASSAGE_TOKENS:
        return [text]
    pieces: list[str] = []
    current: list[str] = []
    for sentence in SENTENCE_END.split(text):
        if current and len(" ".join([*current, sentence]).split()) > MAX_PASSAGE_TOKENS:
            pieces.append(" ".join(current))
            current = []
        current.append(sentence)
    return [*pieces, " ".join(current)] if current else pieces


def _last_content_line(lines: list[str], first: int, last: int) -> int:
    for number in range(last, first - 1, -1):
        if lines[number - 1].strip():
            return number
    return first


def _sections(lines: list[str], headings: dict[int, tuple[int, str]]) -> list[Section]:
    numbers = sorted(headings)
    sections: list[Section] = []
    stack: list[Section] = []
    for index, number in enumerate(numbers):
        level, title = headings[number]
        following = [n for n in numbers[index + 1 :] if headings[n][0] <= level]
        end = _last_content_line(
            lines, number, (following[0] - 1) if following else len(lines)
        )
        own_last = (numbers[index + 1] - 1) if index + 1 < len(numbers) else len(lines)
        while stack and stack[-1].level >= level:
            stack.pop()
        section = Section(
            f"u{index + 1}", title, level, number, end, stack[-1] if stack else None
        )
        section.paragraphs = _paragraphs(lines, number + 1, own_last)
        (section.parent.children if section.parent else sections).append(section)
        stack.append(section)
    return sections


def _locator(line: int) -> Line:
    return {"line_start": line, "line_end": line}


def _unit(
    ref: str,
    parent_ref: str | None,
    ordinal: int,
    title: str,
    origin: str,
    start: int,
    end: int,
) -> Line:
    return {
        "kind": "unit",
        "ref": ref,
        "parent_ref": parent_ref,
        "ordinal": ordinal,
        "title": title,
        "structure_origin": origin,
        "locator_start": _locator(start),
        "locator_end": _locator(end),
    }


def _passages(unit_ref: str, paragraphs: list[tuple[int, int, str]]) -> list[Line]:
    pieces = [
        (start, end, piece)
        for start, end, text in paragraphs
        for piece in _pieces(text)
    ]
    return [
        {
            "kind": "passage",
            "unit_ref": unit_ref,
            "ordinal": ordinal,
            "text": text,
            "locator": {"line_start": start, "line_end": end},
            "ocr": False,
        }
        for ordinal, (start, end, text) in enumerate(pieces)
    ]


def _intro(section: Section) -> Section:
    end = section.paragraphs[-1][1]
    return Section(
        section.ref + INTRO_SUFFIX,
        section.title,
        section.level + 1,
        section.line,
        end,
        section,
        section.paragraphs,
    )


def _output(sections: list[Section], parent_ref: str | None) -> list[Line]:
    lines: list[Line] = []
    for ordinal, section in enumerate(sections):
        lines.append(
            _unit(
                section.ref,
                parent_ref,
                ordinal,
                section.title,
                HEADING_ORIGIN,
                section.line,
                section.end,
            )
        )
        children = (
            [_intro(section), *section.children]
            if section.children and section.paragraphs
            else section.children
        )
        if children:
            lines.extend(_output(children, section.ref))
        else:
            lines.extend(_passages(section.ref, section.paragraphs))
    return lines


def _preamble(lines: list[str], first_heading: int, title: str) -> list[Section]:
    paragraphs = _paragraphs(lines, 1, first_heading - 1)
    if not paragraphs:
        return []
    return [
        Section(
            "u0",
            title,
            NUMBERED_LEVEL,
            paragraphs[0][0],
            paragraphs[-1][1],
            None,
            paragraphs,
        )
    ]


def INGEST(params: dict[str, object]) -> list[Line]:
    lines = _lines(str(params["raw_path"]))
    title = str((params.get("source") or {}).get("title") or "")
    patterns = [
        re.compile(str(p))
        for p in (params.get("params") or {}).get("numbering_patterns") or []
    ]
    headings = _headings(lines, patterns)
    last = max(len(lines), 1)
    if not headings:
        paragraphs = _paragraphs(lines, 1, len(lines))
        return [
            _unit("u0", None, 0, title, NO_STRUCTURE_ORIGIN, 1, last),
            *_passages("u0", paragraphs),
        ]
    roots = [*_preamble(lines, min(headings), title), *_sections(lines, headings)]
    return _output(roots, None)


register("ingest", INGEST)
