import re
from dataclasses import dataclass, replace

import pymupdf

SIZE_RATIO = 1.2
BOLD_FLAG = 16
MAX_TITLE_CHARS = 200
DEFAULT_PATTERNS = (r"^\d+(\.\d+)*(\s|$)", r"^(Cap[ií]tulo|Chapter)\s+\S+")
DOTTED_NUMBER = re.compile(r"^(\d+(?:\.\d+)+)(\s|$)")


@dataclass(frozen=True)
class TextLine:
    page: int
    block: int
    text: str
    size: float
    bold: bool


@dataclass(frozen=True)
class Heading:
    page: int
    title: str
    level: int


def _bold(span: dict) -> bool:
    return bool(span["flags"] & BOLD_FLAG) or "bold" in span["font"].lower()


def text_lines(doc: pymupdf.Document) -> list[TextLine]:
    found: list[TextLine] = []
    for number, page in enumerate(doc, start=1):
        for block in page.get_text("dict", sort=False)["blocks"]:
            for line in block.get("lines", []):
                spans = [span for span in line["spans"] if span["text"].strip()]
                if not spans:
                    continue
                text = " ".join("".join(span["text"] for span in line["spans"]).split())
                size = round(max(span["size"] for span in spans), 1)
                found.append(TextLine(number, block["number"], text, size, all(map(_bold, spans))))
    return found


def _body_size(lines: list[TextLine]) -> float:
    half = sum(len(line.text) for line in lines) / 2
    seen = 0
    for line in sorted(lines, key=lambda each: each.size):
        seen += len(line.text)
        if seen >= half:
            return line.size
    return 0.0


def _is_heading(line: TextLine, body: float, patterns: list[re.Pattern[str]]) -> bool:
    if len(line.text) > MAX_TITLE_CHARS or line.text.isdigit() or not any(map(str.isalnum, line.text)):
        return False
    if line.size >= SIZE_RATIO * body:
        return True
    return line.bold and any(pattern.search(line.text) for pattern in patterns)


def _joined(lines: list[TextLine], patterns: list[re.Pattern[str]]) -> list[TextLine]:
    joined: list[TextLine] = []
    for line in lines:
        previous = joined[-1] if joined else None
        continues = (
            previous is not None
            and (previous.page, previous.block, previous.size) == (line.page, line.block, line.size)
            and not any(pattern.search(line.text) for pattern in patterns)
        )
        if continues:
            joined[-1] = replace(previous, text=f"{previous.text} {line.text}")
        else:
            joined.append(line)
    return joined


def find_headings(lines: list[TextLine], numbering_patterns: list[str]) -> list[Heading]:
    patterns = [re.compile(pattern) for pattern in (*numbering_patterns, *DEFAULT_PATTERNS)]
    body = _body_size(lines)
    found = _joined([line for line in lines if _is_heading(line, body, patterns)], patterns)
    sizes = sorted({line.size for line in found}, reverse=True)
    headings: list[Heading] = []
    for line in found:
        dotted = DOTTED_NUMBER.match(line.text)
        depth = dotted.group(1).count(".") + 1 if dotted else 1
        headings.append(Heading(line.page, line.text, max(sizes.index(line.size) + 1, depth)))
    return headings
