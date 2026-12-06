#!/usr/bin/env python3
import argparse
import hashlib
import io
import json
import re
import sys
import urllib.request
import zipfile
from fractions import Fraction
from dataclasses import dataclass
from pathlib import Path

import av
import pymupdf
from ebooklib import epub
from pptx import Presentation

GUTENBERG_URL = "https://www.gutenberg.org/cache/epub/2000/pg2000.txt"
LIBRIVOX_URL = "https://archive.org/download/don_quijote_vol1_0706_librivox/quijote_vol1_01_cervantes_64kb.mp3"
LIBRIVOX_SHA256 = "a8ea0f202fad4fbcb41353d3ab334c9680b56474598c068b1cdac88d06a53cc4"
CHAPTER_START = re.compile(r"^Cap[ií]tulo (primero|[IVX]+)\.")
CHAPTER_COUNT = 3
SECTION_PARAGRAPHS = 5
FIRST_SENTENCE = re.compile(r"^.+?[.;:?!»](?=\s|$)")

PAGE_WIDTH, PAGE_HEIGHT = 419.53, 595.28
MARGIN_X, MARGIN_TOP, MARGIN_BOTTOM = 40, 50, 55
BODY_SIZE, SECTION_SIZE, CHAPTER_SIZE = 11, 13, 16
LINE_GAP, PARAGRAPH_GAP = 1.35, 6
SCAN_DPI = 200

AUDIO_RATE_M4A = 44100
M4A_BIT_RATE = 64000
M4A_SECONDS = 90
MP4_SECONDS = 20
WAV_START_SECONDS, WAV_END_SECONDS = 10, 16
WAV_RATE = 48000
VIDEO_SIZE = (640, 360)
FIXED_PDF_DATE = "D:20260101000000Z"


@dataclass(frozen=True)
class Section:
    title: str
    paragraphs: tuple[str, ...]


@dataclass(frozen=True)
class Chapter:
    title: str
    sections: tuple[Section, ...]


def download(url: str, target: Path) -> Path:
    if not url.startswith("https://"):
        sys.exit(f"build_corpus.py: refusing non-https URL {url}")
    if not target.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(url, timeout=120) as response:
            target.write_bytes(response.read())
    return target


def sha256_of(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def split_chapters(text: str) -> list[list[str]]:
    lines = text.replace("\r\n", "\n").split("\n")
    starts = [index for index, line in enumerate(lines) if CHAPTER_START.match(line)]
    return [lines[starts[n] : starts[n + 1]] for n in range(CHAPTER_COUNT)]


def paragraphs_of(chapter_lines: list[str]) -> list[str]:
    blocks = "\n".join(chapter_lines).split("\n\n")
    cleaned = [" ".join(block.split()) for block in blocks]
    return [block for block in cleaned[1:] if block]


def build_chapters(gutenberg_text: str) -> list[Chapter]:
    chapters = []
    for number, chapter_lines in enumerate(split_chapters(gutenberg_text), start=1):
        paragraphs = paragraphs_of(chapter_lines)
        sections = tuple(
            Section(f"{number}.{index + 1}", tuple(paragraphs[start : start + SECTION_PARAGRAPHS]))
            for index, start in enumerate(range(0, len(paragraphs), SECTION_PARAGRAPHS))
        )
        chapters.append(Chapter(f"Capítulo {number}", sections))
    return chapters


def markdown_text(chapters: list[Chapter]) -> str:
    parts = []
    for chapter in chapters:
        parts.append(f"# {chapter.title}")
        for section in chapter.sections:
            parts.append(f"## {section.title}")
            parts.extend(section.paragraphs)
    return "\n\n".join(parts) + "\n"


def tree_expectation(chapters: list[Chapter]) -> dict:
    leaves = [(chapter.title, section.title) for chapter in chapters for section in chapter.sections]
    return {
        "leaf_titles": [leaf for _, leaf in leaves],
        "leaf_count": len(leaves),
        "parents": {leaf: parent for parent, leaf in leaves},
    }


class PdfWriter:
    def __init__(self) -> None:
        self.doc = pymupdf.open()
        self.regular = pymupdf.Font("helv")
        self.bold = pymupdf.Font("hebo")
        self.page: pymupdf.Page | None = None
        self.y = 0.0
        self.outline: list[list] = []
        self.first_pages: dict[str, int] = {}

    def new_page(self) -> None:
        self.page = self.doc.new_page(width=PAGE_WIDTH, height=PAGE_HEIGHT)
        self.y = MARGIN_TOP
        number = self.doc.page_count
        text = str(number)
        width = self.regular.text_length(text, fontsize=BODY_SIZE)
        self.page.insert_text(((PAGE_WIDTH - width) / 2, PAGE_HEIGHT - 28), text, fontname="helv", fontsize=BODY_SIZE)

    def ensure_room(self, height: float) -> None:
        if self.page is None or self.y + height > PAGE_HEIGHT - MARGIN_BOTTOM:
            self.new_page()

    def wrap(self, text: str, font: pymupdf.Font, size: float) -> list[str]:
        limit = PAGE_WIDTH - 2 * MARGIN_X
        lines: list[str] = []
        current = ""
        for word in text.split():
            candidate = f"{current} {word}".strip()
            if font.text_length(candidate, fontsize=size) <= limit:
                current = candidate
            else:
                lines.append(current)
                current = word
        return lines + [current]

    def write_lines(self, lines: list[str], fontname: str, size: float) -> None:
        for line in lines:
            self.ensure_room(size * LINE_GAP)
            self.y += size
            self.page.insert_text((MARGIN_X, self.y), line, fontname=fontname, fontsize=size)
            self.y += size * (LINE_GAP - 1)

    def heading(self, title: str, level: int, size: float) -> None:
        self.ensure_room(size * LINE_GAP + BODY_SIZE * LINE_GAP * 3)
        self.y += PARAGRAPH_GAP * 2
        self.outline.append([level, title, self.doc.page_count])
        self.first_pages[title] = self.doc.page_count
        self.write_lines([title], "hebo", size)
        self.y += PARAGRAPH_GAP

    def paragraph(self, text: str) -> None:
        self.write_lines(self.wrap(text, self.regular, BODY_SIZE), "helv", BODY_SIZE)
        self.y += PARAGRAPH_GAP


def render_pdf(chapters: list[Chapter]) -> PdfWriter:
    writer = PdfWriter()
    for chapter in chapters:
        writer.new_page()
        writer.heading(chapter.title, 1, CHAPTER_SIZE)
        for section in chapter.sections:
            writer.heading(section.title, 2, SECTION_SIZE)
            for paragraph in section.paragraphs:
                writer.paragraph(paragraph)
    return writer


def finish_pdf(doc: pymupdf.Document, title: str) -> bytes:
    doc.set_metadata({"title": title, "author": "Miguel de Cervantes Saavedra", "creationDate": FIXED_PDF_DATE, "modDate": FIXED_PDF_DATE, "producer": "", "creator": ""})
    doc.set_page_labels([{"startpage": 0, "prefix": "", "style": "D", "firstpagenum": 1}])
    return doc.tobytes(garbage=4, deflate=True)


def build_pdfs(chapters: list[Chapter], out: Path) -> dict:
    headings = render_pdf(chapters)
    plain_bytes = finish_pdf(headings.doc, "Don Quijote, capítulos 1 a 3")
    (out / "es-quijote-headings.pdf").write_bytes(plain_bytes)

    with_outline = render_pdf(chapters)
    with_outline.doc.set_toc(with_outline.outline)
    toc_bytes = finish_pdf(with_outline.doc, "Don Quijote, capítulos 1 a 3")
    (out / "es-quijote-toc.pdf").write_bytes(toc_bytes)
    build_scanned_pdf(out)
    return with_outline.first_pages


def build_scanned_pdf(out: Path) -> None:
    source = pymupdf.open(out / "es-quijote-toc.pdf")
    scanned = pymupdf.open()
    scanned.insert_pdf(source, from_page=0, to_page=0)
    image = source[1].get_pixmap(dpi=SCAN_DPI).tobytes("png")
    page = scanned.new_page(width=PAGE_WIDTH, height=PAGE_HEIGHT)
    page.insert_image(page.rect, stream=image)
    scanned.set_toc([])
    (out / "es-quijote-scanned.pdf").write_bytes(finish_pdf(scanned, "Don Quijote, capítulos 1 a 3 (escaneado)"))


def pdf_expectation(chapters: list[Chapter], first_pages: dict) -> dict:
    expected = tree_expectation(chapters)
    expected["leaf_first_page"] = {title: first_pages[title] for title in expected["leaf_titles"]}
    return expected


def paragraph_html(text: str) -> str:
    return "<p>" + text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;") + "</p>"


def chapter_body_html(chapter: Chapter) -> str:
    parts = [f"<h1>{chapter.title}</h1>"]
    for section in chapter.sections:
        parts.append(f"<h2>{section.title}</h2>")
        parts.extend(paragraph_html(text) for text in section.paragraphs)
    return "\n".join(parts)


def build_html(chapters: list[Chapter], out: Path) -> None:
    page = (
        '<!doctype html>\n<html lang="es">\n<head>\n<meta charset="utf-8">\n'
        "<title>Don Quijote, capítulo 1</title>\n</head>\n<body>\n"
        f"{chapter_body_html(chapters[0])}\n</body>\n</html>\n"
    )
    (out / "es-quijote.html").write_text(page, encoding="utf-8")


def build_epub(chapters: list[Chapter], out: Path) -> None:
    book = epub.EpubBook()
    book.set_identifier("organon-fixture-es-quijote")
    book.set_title("Don Quijote, capítulos 1 a 3")
    book.set_language("es")
    book.add_author("Miguel de Cervantes Saavedra")
    items = []
    for number, chapter in enumerate(chapters, start=1):
        item = epub.EpubHtml(title=chapter.title, file_name=f"chapter{number}.xhtml", lang="es")
        item.content = chapter_body_html(chapter)
        book.add_item(item)
        items.append(item)
    book.toc = tuple(
        (epub.Section(item.title, item.file_name), [epub.Link(f"{item.file_name}", section.title, f"s{item.file_name}-{section.title}") for section in chapter.sections])
        for item, chapter in zip(items, chapters)
    )
    book.add_item(epub.EpubNcx())
    book.add_item(epub.EpubNav())
    book.spine = items
    target = out / "es-quijote.epub"
    epub.write_epub(str(target), book)
    normalise_zip(target)


def normalise_zip(path: Path) -> None:
    fixed_date = (2026, 1, 1, 0, 0, 0)
    buffer = io.BytesIO()
    with zipfile.ZipFile(path) as source, zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as target:
        for info in sorted(source.infolist(), key=lambda entry: (entry.filename != "mimetype", entry.filename)):
            clean = zipfile.ZipInfo(info.filename, fixed_date)
            clean.compress_type = zipfile.ZIP_STORED if info.filename == "mimetype" else zipfile.ZIP_DEFLATED
            target.writestr(clean, source.read(info.filename))
    path.write_bytes(buffer.getvalue())


def first_sentence(paragraph: str) -> str:
    match = FIRST_SENTENCE.match(paragraph)
    return match.group(0) if match else paragraph


def build_pptx(chapters: list[Chapter], out: Path) -> None:
    presentation = Presentation()
    title_only, title_and_content = presentation.slide_layouts[5], presentation.slide_layouts[1]
    presentation.slides.add_slide(title_only).shapes.title.text = chapters[0].title
    for section in chapters[0].sections[:2]:
        slide = presentation.slides.add_slide(title_and_content)
        slide.shapes.title.text = section.title
        frame = slide.placeholders[1].text_frame
        frame.text = first_sentence(section.paragraphs[0])
        for paragraph in section.paragraphs[1:]:
            frame.add_paragraph().text = first_sentence(paragraph)
    presentation.core_properties.author = "Miguel de Cervantes Saavedra"
    presentation.core_properties.title = "Don Quijote, capítulo 1"
    target = out / "es-quijote.pptx"
    presentation.save(str(target))
    normalise_zip(target)


def decode_mono(source: Path, rate: int, fmt: str, seconds_from: float, seconds_to: float):
    resampler = av.AudioResampler(format=fmt, layout="mono", rate=rate)
    first, last = int(seconds_from * rate), int(seconds_to * rate)
    position = 0
    with av.open(str(source)) as container:
        for frame in container.decode(audio=0):
            for converted in resampler.resample(frame):
                start = position
                position += converted.samples
                if position <= first:
                    continue
                if start >= last:
                    return
                yield trim_frame(converted, start, first, last)
    for converted in resampler.resample(None):
        yield converted


def trim_frame(frame: av.AudioFrame, start: int, first: int, last: int) -> av.AudioFrame:
    keep_from = max(first - start, 0)
    keep_to = min(last - start, frame.samples)
    if keep_from == 0 and keep_to == frame.samples:
        return frame
    plane = bytes(frame.planes[0])
    width = len(plane) // frame.samples
    clipped = av.AudioFrame(format=frame.format.name, layout="mono", samples=keep_to - keep_from)
    clipped.planes[0].update(plane[keep_from * width : keep_to * width])
    clipped.sample_rate = frame.sample_rate
    return clipped


def encode_audio(frames, stream: av.AudioStream, container: av.container.OutputContainer) -> None:
    position = 0
    for frame in frames:
        frame.pts = position
        frame.time_base = Fraction(1, frame.sample_rate)
        position += frame.samples
        container.mux(stream.encode(frame))
    container.mux(stream.encode(None))


def build_m4a(mp3: Path, out: Path) -> None:
    with av.open(str(out / "es-quijote-90s.m4a"), "w", format="ipod") as container:
        stream = container.add_stream("aac", rate=AUDIO_RATE_M4A, layout="mono")
        stream.bit_rate = M4A_BIT_RATE
        encode_audio(decode_mono(mp3, AUDIO_RATE_M4A, "fltp", 0, M4A_SECONDS), stream, container)


def build_wav(mp3: Path, out: Path) -> None:
    with av.open(str(out / "es-recall-6s.wav"), "w", format="wav") as container:
        stream = container.add_stream("pcm_s16le", rate=WAV_RATE, layout="mono")
        encode_audio(decode_mono(mp3, WAV_RATE, "s16", WAV_START_SECONDS, WAV_END_SECONDS), stream, container)


def still_frame_png(folder: Path) -> Path:
    doc = pymupdf.open()
    page = doc.new_page(width=VIDEO_SIZE[0], height=VIDEO_SIZE[1])
    font = pymupdf.Font("hebo")
    width = font.text_length("Don Quijote", fontsize=64)
    page.insert_text(((VIDEO_SIZE[0] - width) / 2, VIDEO_SIZE[1] / 2 + 22), "Don Quijote", fontname="hebo", fontsize=64)
    target = folder / "still.png"
    page.get_pixmap(dpi=72).save(str(target))
    return target


def build_mp4(mp3: Path, out: Path, scratch: Path) -> None:
    with av.open(str(still_frame_png(scratch))) as image:
        still = next(image.decode(video=0)).reformat(width=VIDEO_SIZE[0], height=VIDEO_SIZE[1], format="yuv420p")
    with av.open(str(out / "es-quijote-20s.mp4"), "w", format="mp4") as container:
        video = container.add_stream("libx264", rate=1)
        video.width, video.height, video.pix_fmt = VIDEO_SIZE[0], VIDEO_SIZE[1], "yuv420p"
        audio = container.add_stream("aac", rate=AUDIO_RATE_M4A, layout="mono")
        audio.bit_rate = M4A_BIT_RATE
        for second in range(MP4_SECONDS):
            still.pts = second
            still.time_base = Fraction(1, 1)
            container.mux(video.encode(still))
        container.mux(video.encode(None))
        encode_audio(decode_mono(mp3, AUDIO_RATE_M4A, "fltp", 0, MP4_SECONDS), audio, container)


def build_drawing(out: Path) -> None:
    doc = pymupdf.open()
    page = doc.new_page(width=600, height=400)
    boxes = [pymupdf.Rect(30, 150, 160, 250), pymupdf.Rect(235, 150, 365, 250), pymupdf.Rect(440, 150, 570, 250)]
    for rect, label in zip(boxes, ("A", "B", "C")):
        page.draw_rect(rect, color=(0, 0, 0), width=2)
        page.insert_text((rect.x0 + 58, rect.y0 + 58), label, fontname="hebo", fontsize=28)
    for left, right in zip(boxes, boxes[1:]):
        start, end = pymupdf.Point(left.x1, 200), pymupdf.Point(right.x0, 200)
        page.draw_line(start, end, color=(0, 0, 0), width=2)
        page.draw_polyline([pymupdf.Point(end.x - 12, 192), end, pymupdf.Point(end.x - 12, 208)], color=(0, 0, 0), width=2)
    page.get_pixmap(dpi=72).save(str(out / "drawing.png"))


LICENSES = """# Fixture corpus: origins and licenses

All text and audio of this corpus are in the public domain.

Origin files:

- Gutenberg text: {gutenberg_url} (SHA-256 of the file used: {gutenberg_sha})
- LibriVox recording: {librivox_url} (SHA-256 checked by the builder: {librivox_sha})

Rebuild command, from the repository root (needs network and the packages of `tools/verify/requirements.txt`, `ebooklib==0.21` and `python-pptx==1.0.2`):

```bash
python tools/fixtures/build_corpus.py --origin-dir <folder for the two origin files> --out tests/fixtures/corpus
```

The committed files are the reference. The verifier checks them with `sha256sum -c MANIFEST.sha256` and never builds them again.

| File | Origin URL | Author | License | Build command |
|---|---|---|---|---|
{rows}
"""

TEXT_FILES = {
    "es-quijote.md": "Gutenberg text, chapters 1 to 3 of part 1, as Markdown",
    "es-quijote-toc.pdf": "Built from es-quijote.md with PyMuPDF, with outline",
    "es-quijote-headings.pdf": "Built from es-quijote.md with PyMuPDF, without outline",
    "es-quijote-scanned.pdf": "Built from es-quijote-toc.pdf with PyMuPDF: page 2 is an image",
    "es-quijote.epub": "Built from es-quijote.md with EbookLib",
    "es-quijote.html": "Built from es-quijote.md, chapter 1",
    "es-quijote.pptx": "Built from es-quijote.md with python-pptx, chapter 1",
}
AUDIO_FILES = {
    "es-quijote-90s.m4a": "LibriVox recording, seconds 0 to 90, mono AAC 64 kbit/s, built with PyAV",
    "es-quijote-20s.mp4": "LibriVox recording, seconds 0 to 20, with one still frame, H.264 and AAC, built with PyAV",
    "es-recall-6s.wav": "LibriVox recording, seconds 10 to 16, PCM s16le 48 kHz mono, built with PyAV",
}
COMMAND = "`python tools/fixtures/build_corpus.py --origin-dir <folder> --out tests/fixtures/corpus`"


def license_rows() -> str:
    rows = []
    for name, note in TEXT_FILES.items():
        rows.append(f"| {name} | {GUTENBERG_URL} | Miguel de Cervantes Saavedra (Project Gutenberg eBook #2000) | Public domain | {COMMAND}; {note} |")
    for name, note in AUDIO_FILES.items():
        rows.append(f"| {name} | {LIBRIVOX_URL} | Miguel de Cervantes Saavedra; read by LibriVox volunteers | Public domain | {COMMAND}; {note} |")
    rows.append(f"| drawing.png | none (drawn by the builder) | Organon project | Apache-2.0 | {COMMAND}; three boxes and two arrows with PyMuPDF |")
    rows.append(f"| expected/*.json | none (written by the builder from the section plan) | Organon project | Apache-2.0 | {COMMAND} |")
    return "\n".join(rows)


def write_manifest(out: Path) -> None:
    files = sorted(
        (path for path in out.rglob("*") if path.is_file() and path.name != "MANIFEST.sha256"),
        key=lambda path: path.relative_to(out).as_posix(),
    )
    lines = [f"{sha256_of(path)}  {path.relative_to(out).as_posix()}" for path in files]
    (out / "MANIFEST.sha256").write_text("\n".join(lines) + "\n")


def write_expected(chapters: list[Chapter], first_pages: dict, out: Path) -> None:
    folder = out / "expected"
    folder.mkdir(exist_ok=True)
    single = tree_expectation(chapters[:1])
    documents = {
        "es-quijote-md.json": tree_expectation(chapters),
        "es-quijote-toc-pdf.json": pdf_expectation(chapters, first_pages),
        "es-quijote-headings-pdf.json": pdf_expectation(chapters, first_pages),
        "es-quijote-epub.json": tree_expectation(chapters),
        "es-quijote-html.json": single,
        "es-quijote-pptx.json": {**single, "leaf_titles": single["leaf_titles"][:2], "leaf_count": 2,
                                  "parents": {key: value for key, value in list(single["parents"].items())[:2]}},
    }
    for name, content in documents.items():
        (folder / name).write_text(json.dumps(content, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def build(origin: Path, out: Path) -> None:
    gutenberg = download(GUTENBERG_URL, origin / "pg2000.txt")
    mp3 = download(LIBRIVOX_URL, origin / "quijote_vol1_01_cervantes_64kb.mp3")
    if sha256_of(mp3) != LIBRIVOX_SHA256:
        sys.exit(f"build_corpus.py: SHA-256 of {mp3} does not match the pinned LibriVox hash")
    chapters = build_chapters(gutenberg.read_text(encoding="utf-8"))
    out.mkdir(parents=True, exist_ok=True)
    (out / "es-quijote.md").write_text(markdown_text(chapters), encoding="utf-8")
    first_pages = build_pdfs(chapters, out)
    build_html(chapters, out)
    build_epub(chapters, out)
    build_pptx(chapters, out)
    build_m4a(mp3, out)
    build_wav(mp3, out)
    build_mp4(mp3, out, origin)
    build_drawing(out)
    write_expected(chapters, first_pages, out)
    (out / "LICENSES.md").write_text(
        LICENSES.format(gutenberg_url=GUTENBERG_URL, gutenberg_sha=sha256_of(gutenberg), librivox_url=LIBRIVOX_URL,
                        librivox_sha=LIBRIVOX_SHA256, rows=license_rows()),
        encoding="utf-8",
    )
    write_manifest(out)


def main() -> int:
    parser = argparse.ArgumentParser(description="Build the fixture corpus.")
    parser.add_argument("--origin-dir", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    arguments = parser.parse_args()
    build(arguments.origin_dir, arguments.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
