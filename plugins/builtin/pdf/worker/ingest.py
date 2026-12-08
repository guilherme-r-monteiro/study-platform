import ctypes
import os
import re
import sys
from dataclasses import dataclass, field, replace
from functools import partial
from pathlib import Path

M_ARENA_MAX = -8
MALLOC_ARENAS = 2

os.environ.update({"OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"})
if sys.platform == "linux":
    ctypes.CDLL(None).mallopt(M_ARENA_MAX, MALLOC_ARENAS)
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pymupdf
from headings import Heading, find_headings, text_lines
from labels import edge_lines, line_key, noise_keys, page_label
from layout import page_texts
from ocr import OcrFailed, ocr_missing, run_ocr
from organon_worker import WorkerMethodError, register, report_progress

pymupdf.set_messages(stream=sys.stderr)

MIN_PASSAGE_TOKENS = 100
MAX_PASSAGE_TOKENS = 400
TITLE_LINES = 3
EDGE_TEXT_LINES = 3
INTRO_SUFFIX = ".0"
TERMINAL = tuple(".!?…:")
CLOSING_MARKS = " *_\"'»”’)]"
SENTENCE_END = re.compile(r"(?<=[.!?…])\s+")
PAGE_MARK = re.compile(r"<!-- p\.(\d+)(?: impressa=(\S+))? -->")
PICTURE_MARK = "==> picture"
OWN_LINE_STARTS = ("|", "- ", "* ", "#")

Line = dict[str, object]


@dataclass(frozen=True)
class Page:
    number: int
    text: str
    label: str | None
    ocr: bool = False


@dataclass(frozen=True)
class Run:
    page: Page
    start: int
    end: int
    text: str


Paragraph = tuple[Run, ...]


@dataclass
class Section:
    title: str
    level: int
    start: Run
    paragraphs: list[Paragraph] = field(default_factory=list)
    children: list["Section"] = field(default_factory=list)


def _rows(page: Page) -> list[Run]:
    rows: list[Run] = []
    offset = 0
    for raw in page.text.splitlines(keepends=True):
        text = raw.strip()
        start = offset + len(raw) - len(raw.lstrip())
        rows.append(Run(page, start, start + len(text), text))
        offset += len(raw)
    return rows


def _content_rows(page: Page, noise: set[str]) -> list[Run]:
    rows = [row for row in _rows(page) if PICTURE_MARK not in row.text]
    filled = [index for index, row in enumerate(rows) if row.text]
    edges = {*filled[:EDGE_TEXT_LINES], *filled[-EDGE_TEXT_LINES:]}
    return [row for index, row in enumerate(rows) if not (index in edges and line_key(row.text) in noise)]


def _title_span(rows: list[Run], title: str, first: int) -> tuple[int, int] | None:
    target = line_key(title)
    for index in range(first, len(rows)):
        for count in range(1, TITLE_LINES + 1):
            joined = rows[index : index + count]
            if rows[index].text and line_key("".join(row.text for row in joined)) == target:
                return index, index + len(joined)
    return None


def _anchors(page: Page, rows: list[Run], headings: list[Heading]) -> list[tuple[int, int, Heading, Run]]:
    anchors: list[tuple[int, int, Heading, Run]] = []
    cursor = 0
    for heading in headings:
        span = _title_span(rows, heading.title, cursor)
        if span is None:
            anchors.append((cursor, cursor, heading, Run(page, 0, 0, "")))
            continue
        first, after = span
        anchors.append((first, after, heading, Run(page, rows[first].start, rows[after - 1].end, "")))
        cursor = after
    return anchors


def _join_scope(run: Run) -> int:
    return run.page.number if run.page.ocr else 0


def _continues(paragraph: list[Run], row: Run) -> bool:
    last = paragraph[-1]
    return _join_scope(last) == _join_scope(row) and not last.text.rstrip(CLOSING_MARKS).endswith(TERMINAL)


def _sections(pages: list[Page], noise: dict[int, set[str]], headings: list[Heading], title: str) -> list[Section]:
    sections = [Section(title, 0, Run(pages[0], 0, 0, ""))] if pages else []
    paragraph: list[Run] = []

    def close() -> None:
        if paragraph:
            sections[-1].paragraphs.append(tuple(paragraph))
            paragraph.clear()

    for page in pages:
        rows = _content_rows(page, noise.get(page.number, set()))
        anchors = _anchors(page, rows, [h for h in headings if h.page == page.number])
        gap, new_page, skip_until = False, True, 0
        for index in range(len(rows) + 1):
            for first, after, heading, start in anchors:
                if first == index:
                    close()
                    sections.append(Section(heading.title, heading.level, start))
                    skip_until = max(skip_until, after)
            if index == len(rows) or index < skip_until:
                continue
            row = rows[index]
            if not row.text:
                gap = True
                continue
            if paragraph and (not _continues(paragraph, row) if new_page else gap):
                close()
            paragraph.append(row)
            gap = new_page = False
    close()
    return sections


def _tree(sections: list[Section]) -> list[Section]:
    preamble, headed = sections[0], sections[1:]
    roots = [replace(preamble, level=1, start=preamble.paragraphs[0][0])] if preamble.paragraphs else []
    stack: list[Section] = []
    for section in headed:
        while stack and stack[-1].level >= section.level:
            stack.pop()
        (stack[-1].children if stack else roots).append(section)
        stack.append(section)
    return roots


def _words(runs: Paragraph) -> int:
    return sum(len(run.text.split()) for run in runs)


def _split_run(run: Run) -> list[Run]:
    pieces: list[Run] = []
    first = 0
    for cut in [*SENTENCE_END.finditer(run.text), None]:
        last = cut.start() if cut else len(run.text)
        if last > first:
            pieces.append(Run(run.page, run.start + first, run.start + last, run.text[first:last]))
        first = cut.end() if cut else last
    return pieces


def _short_paragraphs(paragraph: Paragraph) -> list[Paragraph]:
    if _words(paragraph) <= MAX_PASSAGE_TOKENS:
        return [paragraph]
    sentences: list[list[Run]] = [[]]
    for run in (piece for row in paragraph for piece in _split_run(row)):
        sentences[-1].append(run)
        if run.text.rstrip(CLOSING_MARKS).endswith(TERMINAL):
            sentences.append([])
    pieces: list[Paragraph] = []
    for sentence in filter(None, sentences):
        if pieces and _words(pieces[-1]) + _words(tuple(sentence)) <= MAX_PASSAGE_TOKENS:
            pieces[-1] = (*pieces[-1], *sentence)
        else:
            pieces.append(tuple(sentence))
    return pieces


def _fits(group: list[Paragraph], other: list[Paragraph]) -> bool:
    sizes = [sum(map(_words, group)), sum(map(_words, other))]
    same_scope = _join_scope(group[-1][-1]) == _join_scope(other[0][0])
    return same_scope and min(sizes) < MIN_PASSAGE_TOKENS and sum(sizes) <= MAX_PASSAGE_TOKENS


def _groups(paragraphs: list[Paragraph]) -> list[list[Paragraph]]:
    groups: list[list[Paragraph]] = []
    for piece in (short for paragraph in paragraphs for short in _short_paragraphs(paragraph)):
        if groups and sum(map(_words, groups[-1])) < MIN_PASSAGE_TOKENS and _fits(groups[-1], [piece]):
            groups[-1].append(piece)
        else:
            groups.append([piece])
    if len(groups) > 1 and _fits(groups[-2], groups[-1]):
        groups[-2:] = [[*groups[-2], *groups[-1]]]
    return groups


def _joined(runs: Paragraph) -> str:
    text = runs[0].text
    for run in runs[1:]:
        if re.search(r"[^\W\d_]-$", text) and run.text[:1].islower():
            text = text[:-1] + run.text
        elif run.text.startswith(OWN_LINE_STARTS):
            text = f"{text}\n{run.text}"
        else:
            text = f"{text} {run.text}"
    return text


def _locator(first: Run, last: Run) -> Line:
    locator: Line = {"page": first.page.number, "char_start": first.start, "char_end": last.end}
    if first.page.label:
        locator["page_label"] = first.page.label
    if last.page.number != first.page.number:
        locator["page_end"] = last.page.number
    return locator


def _passages(ref: str, paragraphs: list[Paragraph]) -> list[Line]:
    return [
        {
            "kind": "passage",
            "unit_ref": ref,
            "ordinal": ordinal,
            "text": "\n\n".join(map(_joined, group)),
            "locator": _locator(group[0][0], group[-1][-1]),
            "ocr": group[0][0].page.ocr,
        }
        for ordinal, group in enumerate(_groups(paragraphs))
    ]


def _end(section: Section) -> Run:
    if section.children:
        return _end(section.children[-1])
    return section.paragraphs[-1][-1] if section.paragraphs else section.start


def _output(sections: list[Section], parent_ref: str | None, origin: str) -> list[Line]:
    lines: list[Line] = []
    for ordinal, section in enumerate(sections):
        ref = f"u{ordinal + 1}" if parent_ref is None else f"{parent_ref}.{ordinal + 1}"
        end = _end(section)
        lines.append(
            {
                "kind": "unit",
                "ref": ref,
                "parent_ref": parent_ref,
                "ordinal": ordinal,
                "title": section.title,
                "structure_origin": origin,
                "locator_start": _locator(section.start, section.start),
                "locator_end": _locator(end, end),
            }
        )
        if not section.children:
            lines.extend(_passages(ref, section.paragraphs))
            continue
        children = section.children
        if section.paragraphs:
            intro = Section(section.title, section.level + 1, section.start, section.paragraphs)
            children = [intro, *children]
        lines.extend(_output(children, ref, origin))
    return lines


def _layer_pages(path: Path, labels: dict[int, str | None]) -> list[Page]:
    parts = PAGE_MARK.split(path.read_text(encoding="utf-8-sig"))
    return [
        Page(int(number), text.strip(), printed or labels.get(int(number)))
        for number, printed, text in zip(parts[1::3], parts[2::3], parts[3::3], strict=True)
    ]


def _extracted_pages(doc: pymupdf.Document, raw_path: str, labels: dict[int, str | None]) -> list[Page]:
    plain = {index + 1: page.get_text("text") for index, page in enumerate(doc)}
    try:
        recognized = ocr_missing(plain, partial(run_ocr, raw_path, on_batch=report_progress))
    except OcrFailed as error:
        raise WorkerMethodError("ocr_failed", str(error)) from error
    markdown = page_texts(doc)
    pages: list[Page] = []
    for number in plain:
        if number not in recognized:
            pages.append(Page(number, markdown[number - 1], labels[number]))
            continue
        text = recognized[number]
        edges = [line for line in text.splitlines() if line]
        label = labels[number] or page_label("", edges[:1] + edges[-1:])
        pages.append(Page(number, text, label, ocr=True))
    return pages


def _warnings(pages: list[Page]) -> list[Line]:
    return [
        {"kind": "warning", "code": code, "message": message.format(page=page.number), "locator": {"page": page.number}}
        for page in pages
        if page.ocr
        for code, message in (
            ("page_without_text", "page {page} has no text layer"),
            ("page_ocr", "page {page} was read with OCR"),
        )
    ]


def _open(raw_path: str) -> pymupdf.Document:
    try:
        doc = pymupdf.open(raw_path, filetype="pdf")
    except (pymupdf.FileDataError, pymupdf.EmptyFileError) as error:
        raise WorkerMethodError("unreadable_file", str(error)) from error
    if doc.needs_pass:
        raise WorkerMethodError("unreadable_file", "the PDF needs a password")
    return doc


def INGEST(params: dict[str, object]) -> list[Line]:
    raw_path = str(params["raw_path"])
    title = str((params.get("source") or {}).get("title") or "")
    options = params.get("params") or {}
    doc = _open(raw_path)
    edges = {index + 1: edge_lines(page) for index, page in enumerate(doc)}
    labels = {number: page_label(doc[number - 1].get_label(), found) for number, found in edges.items()}
    layer = options.get("text_layer_path")
    pages = _layer_pages(Path(str(layer)), labels) if layer else _extracted_pages(doc, raw_path, labels)
    noise = noise_keys(edges)
    for page in pages:
        if page.ocr:
            filled = [line for line in page.text.splitlines() if line]
            noise[page.number] = noise_keys({page.number: filled[:1] + filled[-1:]})[page.number]
    toc = doc.get_toc()
    if toc:
        origin = "toc"
        headings = [Heading(min(max(page, 1), doc.page_count), name.strip(), level) for level, name, page in toc]
    else:
        origin = "heading"
        lines = [line for line in text_lines(doc) if line_key(line.text) not in noise.get(line.page, set())]
        headings = find_headings(lines, list(options.get("numbering_patterns") or []))
    sections = _sections(pages, noise, headings, title)
    if not headings:
        origin = "page_range"
    roots = _tree(sections) if sections else []
    return [*_output(roots, None, origin), *_warnings(pages)]


register("ingest", INGEST)
