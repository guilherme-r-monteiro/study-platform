import sys
from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from enum import StrEnum
from pathlib import Path
from typing import TYPE_CHECKING

sys.path.append(str(Path(__file__).resolve().parents[2] / "pdf" / "worker"))

import pymupdf
from labels import edge_lines, line_key, page_label
from organon_worker import WorkerMethodError

if TYPE_CHECKING:
    from docling_core.types.doc import DocItem, DoclingDocument

MODEL_FOLDER = "docling"
MANIFEST_NAME = "MANIFEST.sha256"
FIGURE_FOLDER = "figures"
IMAGE_SCALE = 2.0
MIN_PASSAGE_WORDS = 100
MAX_PASSAGE_WORDS = 400
SEPARATOR = "\n\n"
OPENING_MARKS = "^_{"
TIGHT_MARKS = "^_{}"
REGION_DIGITS = 2

Line = dict[str, object]


class Label(StrEnum):
    TITLE = "title"
    SECTION_HEADER = "section_header"
    FORMULA = "formula"
    TABLE = "table"
    DOCUMENT_INDEX = "document_index"
    PICTURE = "picture"
    CHART = "chart"
    LIST_ITEM = "list_item"
    CODE = "code"
    INLINE = "inline"


class Kind(StrEnum):
    HEADING = "heading"
    TEXT = "text"
    FIGURE = "figure"
    FAILED_FORMULA = "failed_formula"


class Origin(StrEnum):
    TOC = "toc"
    HEADING = "heading"
    PAGE_RANGE = "page_range"


@dataclass(frozen=True)
class Block:
    kind: Kind
    page: int
    text: str = ""
    level: int = 1
    region: tuple[float, ...] = ()
    item: "DocItem | None" = None
    inline_group: str | None = None
    start: int = 0

    @property
    def end(self) -> int:
        return self.start + len(self.text)


@dataclass(frozen=True)
class Section:
    title: str
    level: int
    start: Block
    blocks: list[Block] = field(default_factory=list)
    children: list["Section"] = field(default_factory=list)


def tighten(latex: str) -> str:
    tokens = latex.split()
    pieces = tokens[:1]
    for previous, token in zip(tokens, tokens[1:]):
        script = (previous[-1] in OPENING_MARKS or token[0] in TIGHT_MARKS) and not previous.endswith("\\")
        letters = all(len(each) == 1 and each.isalnum() for each in (previous, token))
        pieces.append(token if script or letters else f" {token}")
    return "".join(pieces)


def _region(document: "DoclingDocument", item: "DocItem") -> tuple[float, ...]:
    prov = item.prov[0]
    box = prov.bbox.to_top_left_origin(page_height=document.pages[prov.page_no].size.height)
    return tuple(round(value, REGION_DIGITS) for value in (box.l, box.t, box.r, box.b))


def _formula(page: int, latex: str, group: str | None) -> Block:
    if not latex.strip():
        return Block(Kind.FAILED_FORMULA, page)
    mark = "$" if group else "$$"
    return Block(Kind.TEXT, page, f"{mark}{tighten(latex)}{mark}", inline_group=group)


def _markdown(document: "DoclingDocument", item: "DocItem") -> str:
    if item.label in (Label.TABLE, Label.DOCUMENT_INDEX):
        return item.export_to_markdown(document)
    if item.label == Label.LIST_ITEM:
        return f"- {item.text}"
    if item.label == Label.CODE:
        return f"```\n{item.text}\n```"
    return item.text


def _block(document: "DoclingDocument", item: "DocItem", group: str | None) -> Block:
    page = item.prov[0].page_no
    if item.label == Label.FORMULA:
        return _formula(page, item.text, group)
    if item.label in (Label.PICTURE, Label.CHART):
        caption = item.caption_text(document)
        return Block(Kind.FIGURE, page, caption, region=_region(document, item), item=item)
    if item.label in (Label.TITLE, Label.SECTION_HEADER):
        level = 1 if item.label == Label.TITLE else item.level
        return Block(Kind.HEADING, page, " ".join(item.text.split()), level=level)
    return Block(Kind.TEXT, page, _markdown(document, item).strip(), inline_group=group)


def read_blocks(document: "DoclingDocument") -> list[Block]:
    inline = {group.self_ref for group in document.groups if group.label == Label.INLINE}
    blocks: list[Block] = []
    for item, _ in document.iterate_items():
        if not item.prov:
            continue
        group = item.parent.cref if item.parent and item.parent.cref in inline else None
        block = _block(document, item, group)
        if block.kind == Kind.TEXT and not block.text:
            continue
        previous = blocks[-1] if blocks else None
        if group and previous and previous.inline_group == group:
            blocks[-1] = replace(previous, text=f"{previous.text} {block.text}")
        else:
            blocks.append(block)
    return blocks


def _insertion(blocks: list[Block], first: int, page: int) -> int:
    return next((index for index in range(first, len(blocks)) if blocks[index].page >= page), len(blocks))


def apply_toc(blocks: list[Block], toc: list[tuple[int, str, int]]) -> list[Block]:
    merged = [replace(b, kind=Kind.TEXT) if b.kind == Kind.HEADING else b for b in blocks]
    cursor = 0
    for level, title, page in toc:
        heading = Block(Kind.HEADING, max(page, 1), title.strip(), level=level)
        found = next(
            (
                index
                for index in range(cursor, len(merged))
                if merged[index].page == heading.page and line_key(merged[index].text) == line_key(title)
            ),
            None,
        )
        index = _insertion(merged, cursor, heading.page) if found is None else found
        merged[index : index + (found is not None)] = [heading]
        cursor = index + 1
    return merged


def _placed(blocks: Iterable[Block]) -> list[Block]:
    offsets: dict[int, int] = {}
    placed: list[Block] = []
    for block in blocks:
        start = offsets.get(block.page, 0)
        placed.append(replace(block, start=start))
        if block.kind in (Kind.TEXT, Kind.HEADING):
            offsets[block.page] = start + len(block.text) + len(SEPARATOR)
    return placed


def build_sections(blocks: list[Block], title: str) -> list[Section]:
    preamble = Section(title, 1, blocks[0] if blocks else Block(Kind.TEXT, 1))
    roots: list[Section] = [preamble]
    stack: list[Section] = []
    for block in blocks:
        if block.kind != Kind.HEADING:
            (stack[-1] if stack else preamble).blocks.append(block)
            continue
        while stack and stack[-1].level >= block.level:
            stack.pop()
        section = Section(block.text, block.level, block)
        (stack[-1].children if stack else roots).append(section)
        stack.append(section)
    has_content = any(block.kind != Kind.FAILED_FORMULA for block in preamble.blocks)
    return roots if has_content or len(roots) == 1 else roots[1:]


def _words(blocks: list[Block]) -> int:
    return sum(len(block.text.split()) for block in blocks)


def _fits(group: list[Block], other: list[Block]) -> bool:
    sizes = (_words(group), _words(other))
    return min(sizes) < MIN_PASSAGE_WORDS and sum(sizes) <= MAX_PASSAGE_WORDS


def _groups(blocks: list[Block]) -> list[list[Block]]:
    groups: list[list[Block]] = []
    for block in blocks:
        if groups and _words(groups[-1]) < MIN_PASSAGE_WORDS and _fits(groups[-1], [block]):
            groups[-1].append(block)
        else:
            groups.append([block])
    if len(groups) > 1 and _fits(groups[-2], groups[-1]):
        groups[-2:] = [[*groups[-2], *groups[-1]]]
    return groups


def _locator(first: Block, last: Block, labels: dict[int, str | None]) -> Line:
    locator: Line = {"page": first.page, "char_start": first.start, "char_end": last.end}
    if labels.get(first.page):
        locator["page_label"] = labels[first.page]
    if last.page != first.page:
        locator["page_end"] = last.page
    return locator


def _passages(ref: str, blocks: list[Block], labels: dict[int, str | None]) -> list[Line]:
    return [
        {
            "kind": "passage",
            "unit_ref": ref,
            "ordinal": ordinal,
            "text": SEPARATOR.join(block.text for block in group),
            "locator": _locator(group[0], group[-1], labels),
            "ocr": False,
        }
        for ordinal, group in enumerate(_groups([block for block in blocks if block.kind == Kind.TEXT]))
    ]


def _end(section: Section) -> Block:
    if section.children:
        return _end(section.children[-1])
    texts = [block for block in section.blocks if block.kind == Kind.TEXT]
    return texts[-1] if texts else section.start


class _Writer:
    def __init__(self, document: "DoclingDocument", origin: Origin, labels: dict[int, str | None], out_dir: Path):
        self.document = document
        self.origin = origin
        self.labels = labels
        self.out_dir = out_dir
        self.figures = 0

    def figure(self, ref: str, block: Block) -> Line:
        image = block.item.get_image(self.document)
        if image is None:
            return _warning("figure_failed", f"page {block.page}: a figure has no image", block.page)
        self.figures += 1
        name = f"{FIGURE_FOLDER}/{self.figures}.png"
        (self.out_dir / FIGURE_FOLDER).mkdir(exist_ok=True)
        image.save(self.out_dir / name)
        return {
            "kind": "figure",
            "unit_ref": ref,
            "file": name,
            "page": block.page,
            "region": list(block.region),
            "caption": block.text,
        }

    def units(self, sections: list[Section], parent_ref: str | None) -> list[Line]:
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
                    "structure_origin": self.origin,
                    "locator_start": _locator(section.start, section.start, self.labels),
                    "locator_end": _locator(end, end, self.labels),
                }
            )
            lines.extend(self.content(ref, section))
        return lines

    def content(self, ref: str, section: Section) -> list[Line]:
        if not section.children:
            figures = [self.figure(ref, block) for block in section.blocks if block.kind == Kind.FIGURE]
            return [*_passages(ref, section.blocks, self.labels), *figures]
        children = section.children
        if any(block.kind in (Kind.TEXT, Kind.FIGURE) for block in section.blocks):
            children = [replace(section, level=section.level + 1, children=[]), *children]
        return self.units(children, ref)


def _warning(code: str, message: str, page: int) -> Line:
    return {"kind": "warning", "code": code, "message": message, "locator": {"page": page}}


def _warnings(blocks: list[Block], pages: Iterable[int]) -> list[Line]:
    failed = [
        _warning("formula_failed", f"page {block.page}: a formula has no LaTeX", block.page)
        for block in blocks
        if block.kind == Kind.FAILED_FORMULA
    ]
    filled = {block.page for block in blocks if block.kind in (Kind.TEXT, Kind.HEADING)}
    empty = [
        _warning("page_without_text", f"page {page} has no text", page) for page in pages if page not in filled
    ]
    return [*failed, *empty]


def to_lines(
    document: "DoclingDocument",
    title: str,
    toc: list[tuple[int, str, int]],
    labels: dict[int, str | None],
    out_dir: Path,
) -> list[Line]:
    found = read_blocks(document)
    blocks = _placed(apply_toc(found, toc) if toc else found)
    has_headings = any(block.kind == Kind.HEADING for block in blocks)
    origin = Origin.TOC if toc else Origin.HEADING if has_headings else Origin.PAGE_RANGE
    units = _Writer(document, origin, labels, out_dir).units(build_sections(blocks, title), None)
    return [*units, *_warnings(blocks, document.pages)]


def _outline_and_labels(raw_path: str) -> tuple[list[tuple[int, str, int]], dict[int, str | None]]:
    try:
        with pymupdf.open(raw_path, filetype="pdf") as pdf:
            if pdf.needs_pass:
                raise WorkerMethodError("unreadable_file", "the PDF needs a password")
            labels = {n: page_label(page.get_label(), edge_lines(page)) for n, page in enumerate(pdf, start=1)}
            return [(level, name, page) for level, name, page in pdf.get_toc()], labels
    except (pymupdf.FileDataError, pymupdf.EmptyFileError) as error:
        raise WorkerMethodError("unreadable_file", str(error)) from error


def _converted(raw_path: str, models: Path, threads: int) -> "DoclingDocument":
    from docling.datamodel.accelerator_options import AcceleratorOptions
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import PdfPipelineOptions
    from docling.document_converter import DocumentConverter, PdfFormatOption

    if not (models / MANIFEST_NAME).is_file():
        raise WorkerMethodError("model_check_failed", "the Docling models are missing; run: organon setup")
    options = PdfPipelineOptions(
        do_formula_enrichment=True,
        do_table_structure=True,
        generate_picture_images=True,
        images_scale=IMAGE_SCALE,
        do_ocr=False,
        artifacts_path=models,
        accelerator_options=AcceleratorOptions(num_threads=threads),
    )
    converter = DocumentConverter(
        allowed_formats=[InputFormat.PDF],
        format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=options)},
    )
    return converter.convert(raw_path).document


def ingest(params: dict[str, object]) -> list[Line]:
    raw_path = str(params["raw_path"])
    title = str((params.get("source") or {}).get("title") or "")
    toc, labels = _outline_and_labels(raw_path)
    document = _converted(raw_path, Path(str(params["model_dir"])) / MODEL_FOLDER, int(params["threads"]))
    return to_lines(document, title, toc, labels, Path(str(params["out_path"])).parent)
