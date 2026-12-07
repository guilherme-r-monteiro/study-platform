import re
import sys
from collections.abc import Iterator
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import trafilatura
from lxml.html import Element, HtmlElement
from organon_worker import WorkerMethodError, register
from outline import Heading, Line, Span, unit_lines

HEADING = re.compile(r"^(#{1,6})[ \t]+(.+?)[ \t]*$")
FENCE = "```"
HEADING_ORIGIN = "heading"
NO_STRUCTURE_ORIGIN = "page_range"
UNREADABLE = "unreadable_file"
PART = 0
TOP_LEVEL = 1
CONTENT_TAGS = ("main", "article")


def _with_main(tree: HtmlElement) -> HtmlElement:
    body = tree.find("body")
    if body is None or any(True for _ in body.iter(*CONTENT_TAGS)):
        return tree
    main = Element("main")
    main.extend(list(body))
    body.append(main)
    return tree


def _extract(raw_path: str) -> str:
    try:
        tree = trafilatura.load_html(Path(raw_path).read_bytes())
        markdown = None if tree is None else trafilatura.extract(
            _with_main(tree), output_format="markdown", include_tables=True
        )
    except Exception as error:
        raise WorkerMethodError(UNREADABLE, f"{type(error).__name__}: {error}") from error
    if not markdown:
        raise WorkerMethodError(UNREADABLE, "the page has no readable content")
    return markdown


def _lines(markdown: str) -> Iterator[tuple[int, str]]:
    offset = 0
    for line in markdown.split("\n"):
        yield offset, line
        offset += len(line) + 1


def _blocks(markdown: str) -> Iterator[tuple[Span, re.Match[str] | None]]:
    start: int | None = None
    end = 0
    fenced = False
    for offset, line in _lines(markdown):
        heading = None if fenced else HEADING.match(line)
        opens = not fenced and line.startswith(FENCE)
        if start is not None and (heading or opens or (not fenced and not line.strip())):
            yield Span(PART, start, end), None
            start = None
        if heading:
            yield Span(PART, offset, offset + len(line)), heading
            continue
        if line.startswith(FENCE):
            fenced = not fenced
        if line.strip() or fenced:
            start = offset if start is None else start
            end = offset + len(line.rstrip())
    if start is not None:
        yield Span(PART, start, end), None


def _headings(markdown: str, source_title: str) -> list[Heading]:
    sections: list[tuple[str, int, Span, list[Span]]] = []
    for span, match in _blocks(markdown):
        if match:
            sections.append((match.group(2), len(match.group(1)), span, []))
            continue
        if not sections:
            sections.append((source_title, TOP_LEVEL, span, []))
        sections[-1][3].append(span)
    return [Heading(title, level, anchor, tuple(content)) for title, level, anchor, content in sections]


def _locate(span: Span, path: list[str]) -> Line:
    return {"heading_path": list(path), "char_start": span.start, "char_end": span.end}


def INGEST(params: dict[str, object]) -> list[Line]:
    source_title = str((params.get("source") or {}).get("title") or "")
    markdown = _extract(str(params["raw_path"]))
    has_headings = any(match for _, match in _blocks(markdown))
    origin = HEADING_ORIGIN if has_headings else NO_STRUCTURE_ORIGIN
    return unit_lines({PART: markdown}, _headings(markdown, source_title), origin, _locate)


register("ingest", INGEST)
