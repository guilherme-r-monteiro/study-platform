import posixpath
import sys
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import unquote

sys.path.insert(0, str(Path(__file__).resolve().parent))

from ebooklib import epub
from organon_worker import WorkerMethodError, register
from outline import Heading, Line, Span, unit_lines
from xhtml import Block, blocks_of

TOC_ORIGIN = "toc"
HEADING_ORIGIN = "heading"
UNREADABLE = "unreadable_file"
SEPARATOR = "\n\n"
TOP_LEVEL = 1


@dataclass(frozen=True)
class Placed:
    file: str
    span: Span
    block: Block


@dataclass(frozen=True)
class Entry:
    title: str
    level: int
    position: int
    consumes_heading: bool

    @property
    def content_start(self) -> int:
        return self.position + int(self.consumes_heading)


def _spine_documents(book: epub.EpubBook) -> Iterator[tuple[int, str, list[Block]]]:
    for number, (item_id, _) in enumerate(book.spine, start=1):
        item = book.get_item_with_id(item_id)
        if item is None or isinstance(item, epub.EpubNav):
            continue
        yield number, posixpath.normpath(item.get_name()), blocks_of(item.content)


def _placed(number: int, file: str, blocks: list[Block]) -> Iterator[Placed]:
    offset = 0
    for block in blocks:
        end = offset + len(block.markdown)
        yield Placed(file, Span(number, offset, end), block)
        offset = end + len(SEPARATOR)


def _read(raw_path: str) -> tuple[list[tuple[str, str, int]], dict[int, str], list[Placed]]:
    try:
        book = epub.read_epub(raw_path, options={"ignore_ncx": True})
        documents = list(_spine_documents(book))
        navigation = list(_navigation(book.toc, TOP_LEVEL))
    except Exception as error:
        raise WorkerMethodError(UNREADABLE, f"{type(error).__name__}: {error}") from error
    texts = {number: SEPARATOR.join(b.markdown for b in blocks) for number, _, blocks in documents}
    placed = [p for number, file, blocks in documents for p in _placed(number, file, blocks)]
    return navigation, texts, placed


def _navigation(entries: object, level: int) -> Iterator[tuple[str, str, int]]:
    for entry in entries:
        node, children = entry if isinstance(entry, tuple | list) else (entry, [])
        title = " ".join(str(node.title or "").split())
        yield title, str(node.href or ""), level
        yield from _navigation(children, level + 1)


def _same(first: str, second: str) -> bool:
    return " ".join(first.split()).casefold() == " ".join(second.split()).casefold()


def _position(title: str, href: str, placed: list[Placed], after: int) -> int | None:
    path, _, anchor = href.partition("#")
    file = posixpath.normpath(unquote(path))
    in_file = [index for index, p in enumerate(placed) if p.file == file]
    if not in_file:
        return None
    by_anchor = [i for i in in_file if unquote(anchor) in placed[i].block.ids]
    by_title = [i for i in in_file if i >= after and placed[i].block.level and _same(placed[i].block.title, title)]
    return (by_anchor or by_title or in_file)[0]


def _entries(navigation: list[tuple[str, str, int]], placed: list[Placed]) -> list[Entry]:
    entries: list[Entry] = []
    after = 0
    for title, href, level in navigation:
        position = _position(title, href, placed, after)
        if position is None:
            continue
        heading = placed[position].block
        entries.append(Entry(title or heading.title, level, position, heading.level is not None))
        after = position
    return entries


def _heading(entry: Entry, end: int, placed: list[Placed]) -> Heading:
    content = tuple(p.span for p in placed[entry.content_start : end])
    return Heading(entry.title, entry.level, placed[entry.position].span, content)


def _from_navigation(entries: list[Entry], placed: list[Placed], source_title: str) -> list[Heading]:
    order = sorted(range(len(entries)), key=lambda index: entries[index].position)
    ends = {index: entries[following].position for index, following in zip(order, order[1:])}
    headings = [_heading(entry, ends.get(index, len(placed)), placed) for index, entry in enumerate(entries)]
    first = entries[order[0]].position
    if first == 0:
        return headings
    preamble = Entry(source_title, TOP_LEVEL, 0, False)
    return [_heading(preamble, first, placed), *headings]


def _per_document(placed: list[Placed], source_title: str) -> list[Heading]:
    headings: list[Heading] = []
    for number in dict.fromkeys(p.span.part for p in placed):
        own = [p for p in placed if p.span.part == number]
        found = next((p for p in own if p.block.level and p.block.title), None)
        content = tuple(p.span for p in own if p is not found)
        title = found.block.title if found else source_title
        headings.append(Heading(title, TOP_LEVEL, (found or own[0]).span, content))
    return headings


def _locate(span: Span, path: list[str]) -> Line:
    return {"spine": span.part, "char_start": span.start, "char_end": span.end}


def INGEST(params: dict[str, object]) -> list[Line]:
    source_title = str((params.get("source") or {}).get("title") or "")
    navigation, texts, placed = _read(str(params["raw_path"]))
    if not placed:
        raise WorkerMethodError(UNREADABLE, "the book has no text")
    entries = _entries(navigation, placed)
    if entries:
        return unit_lines(texts, _from_navigation(entries, placed, source_title), TOC_ORIGIN, _locate)
    return unit_lines(texts, _per_document(placed, source_title), HEADING_ORIGIN, _locate)


register("ingest", INGEST)
