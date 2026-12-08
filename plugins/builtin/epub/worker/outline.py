import re
from collections.abc import Callable
from dataclasses import dataclass, field

MIN_PASSAGE_TOKENS = 100
MAX_PASSAGE_TOKENS = 400
SENTENCE_END = re.compile(r"(?<=[.!?…])\s+|\n")
UNSPLIT_PREFIXES = ("|", "```")
INTRO_SUFFIX = ".0"

Line = dict[str, object]


@dataclass(frozen=True)
class Span:
    part: int
    start: int
    end: int


@dataclass(frozen=True)
class Heading:
    title: str
    level: int
    anchor: Span
    content: tuple[Span, ...]


Locator = Callable[[Span, list[str]], Line]


@dataclass
class _Unit:
    ref: str
    heading: Heading
    children: list["_Unit"] = field(default_factory=list)

    def last_span(self) -> Span:
        if self.children:
            return self.children[-1].last_span()
        return self.heading.content[-1] if self.heading.content else self.heading.anchor


def _tokens(texts: dict[int, str], span: Span) -> int:
    return len(texts[span.part][span.start : span.end].split())


def _split(texts: dict[int, str], span: Span) -> list[Span]:
    text = texts[span.part][span.start : span.end]
    if len(text.split()) <= MAX_PASSAGE_TOKENS or text.startswith(UNSPLIT_PREFIXES):
        return [span]
    breaks = list(SENTENCE_END.finditer(text))
    starts = [0, *(match.end() for match in breaks)]
    ends = [*(match.start() for match in breaks), len(text)]
    sentences = [Span(span.part, span.start + a, span.start + b) for a, b in zip(starts, ends) if b > a]
    pieces: list[Span] = []
    for sentence in sentences:
        joined = Span(span.part, pieces[-1].start, sentence.end) if pieces else sentence
        if pieces and _tokens(texts, joined) <= MAX_PASSAGE_TOKENS:
            pieces[-1] = joined
        else:
            pieces.append(sentence)
    return pieces


def _fits(texts: dict[int, str], first: Span, second: Span) -> bool:
    joined = Span(first.part, first.start, second.end)
    return first.part == second.part and _tokens(texts, joined) <= MAX_PASSAGE_TOKENS


def _chunks(texts: dict[int, str], content: tuple[Span, ...]) -> list[Span]:
    chunks: list[Span] = []
    for piece in (piece for span in content for piece in _split(texts, span)):
        if chunks and _tokens(texts, chunks[-1]) < MIN_PASSAGE_TOKENS and _fits(texts, chunks[-1], piece):
            chunks[-1] = Span(piece.part, chunks[-1].start, piece.end)
        else:
            chunks.append(piece)
    if len(chunks) > 1 and _tokens(texts, chunks[-1]) < MIN_PASSAGE_TOKENS and _fits(texts, chunks[-2], chunks[-1]):
        tail = chunks.pop()
        chunks[-1] = Span(tail.part, chunks[-1].start, tail.end)
    return chunks


def _tree(headings: list[Heading]) -> list[_Unit]:
    roots: list[_Unit] = []
    stack: list[_Unit] = []
    for number, heading in enumerate(headings, start=1):
        while stack and stack[-1].heading.level >= heading.level:
            stack.pop()
        unit = _Unit(f"u{number}", heading)
        (stack[-1].children if stack else roots).append(unit)
        stack.append(unit)
    return roots


def _with_intro(unit: _Unit) -> list[_Unit]:
    if not unit.heading.content:
        return unit.children
    return [_Unit(unit.ref + INTRO_SUFFIX, unit.heading), *unit.children]


def unit_lines(texts: dict[int, str], headings: list[Heading], origin: str, locate: Locator) -> list[Line]:
    def output(units: list[_Unit], parent_ref: str | None, path: list[str]) -> list[Line]:
        lines: list[Line] = []
        for ordinal, unit in enumerate(units):
            is_intro = unit.ref.endswith(INTRO_SUFFIX)
            own_path = path if is_intro else [*path, unit.heading.title]
            lines.append(
                {
                    "kind": "unit",
                    "ref": unit.ref,
                    "parent_ref": parent_ref,
                    "ordinal": ordinal,
                    "title": unit.heading.title,
                    "structure_origin": origin,
                    "locator_start": locate(unit.heading.anchor, own_path),
                    "locator_end": locate(unit.last_span(), own_path),
                }
            )
            if unit.children:
                lines.extend(output(_with_intro(unit), unit.ref, own_path))
                continue
            lines.extend(
                {
                    "kind": "passage",
                    "unit_ref": unit.ref,
                    "ordinal": index,
                    "text": texts[span.part][span.start : span.end],
                    "locator": locate(span, own_path),
                    "ocr": False,
                }
                for index, span in enumerate(_chunks(texts, unit.heading.content))
            )
        return lines

    return output(_tree(headings), None, [])
