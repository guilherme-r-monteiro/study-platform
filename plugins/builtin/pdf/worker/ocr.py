import json
import os
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from statistics import median

import numpy
import pymupdf

MIN_TEXT_CHARS = 40
OCR_DPI = 200
MAX_IMAGE_SIDE = 1700
PARALLEL_CHILDREN = 2
POINTS_PER_INCH = 72
PARAGRAPH_GAP = 0.8
WORD_GAP = 0.22
WORD_GAP_TO_LETTER_GAP = 2.0
BREAK_AFTER_MARKS = frozenset(",;:")
CHILD_ENV = {"MALLOC_ARENA_MAX": "1", "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "OPENCV_FOR_THREADS_NUM": "1"}


class OcrFailed(RuntimeError):
    pass


def ocr_missing(texts: dict[int, str], run: Callable[[list[int]], dict[int, str]]) -> dict[int, str]:
    pages = sorted(page for page, text in texts.items() if len(text.strip()) < MIN_TEXT_CHARS)
    return run(pages) if pages else {}


def _start_child(raw_path: str, page: int) -> subprocess.Popen[str]:
    return subprocess.Popen(
        [sys.executable, "-I", "-B", str(Path(__file__).resolve()), raw_path, str(page)],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=os.environ | CHILD_ENV,
        encoding="utf-8",
    )


def _child_text(page: int, child: subprocess.Popen[str]) -> str:
    output, errors = child.communicate()
    if child.returncode != 0:
        raise OcrFailed(f"page {page}: {errors.strip()[-500:]}")
    return json.loads(output.splitlines()[-1])


def run_ocr(raw_path: str, pages: list[int], on_batch: Callable[[int, int], None]) -> dict[int, str]:
    texts: dict[int, str] = {}
    for start in range(0, len(pages), PARALLEL_CHILDREN):
        batch = pages[start : start + PARALLEL_CHILDREN]
        children = [(page, _start_child(raw_path, page)) for page in batch]
        texts |= {page: _child_text(page, child) for page, child in children}
        on_batch(len(texts), len(pages))
    return texts


def _word_gaps(image: "numpy.ndarray", box: list) -> list[float]:
    xs, ys = [point[0] for point in box], [point[1] for point in box]
    left, top = max(int(min(xs)), 0), max(int(min(ys)), 0)
    grey = image[top : int(max(ys)), left : int(max(xs))].mean(axis=2)
    if not grey.size:
        return []
    inked = (grey < (grey.min() + grey.max()) / 2).any(axis=0).nonzero()[0]
    gaps = [(start, end) for start, end in zip(inked, inked[1:]) if end - start > 1]
    if not gaps:
        return []
    letter_gap = median(end - start - 1 for start, end in gaps)
    widest = max(WORD_GAP * (max(ys) - min(ys)), WORD_GAP_TO_LETTER_GAP * letter_gap)
    return [left + (start + end) / 2 for start, end in gaps if end - start - 1 > widest]


def _may_break(before: str, after: str) -> bool:
    return after.isalpha() and (before.isalpha() or before in BREAK_AFTER_MARKS)


def _spaced(text: str, char_boxes: list, chars: list[str], gaps: list[float]) -> str:
    if "".join(chars) != text:
        return text
    centres = [sum(point[0] for point in box) / len(box) for box in char_boxes]
    starts = {next((index for index, centre in enumerate(centres) if centre > gap), 0) for gap in gaps}
    return "".join(
        f" {char}" if index in starts and index and _may_break(chars[index - 1], char) else char
        for index, char in enumerate(chars)
    )


def _turned(engine: "RapidOCR", image: "numpy.ndarray", box: list) -> bool:
    crops = engine.get_crop_img_list(image, [numpy.array(box, dtype=numpy.float32)])
    _images, [(label, score)], _timing = engine.text_cls(crops)
    return "180" in label and score > engine.text_cls.cls_thresh


def _is_upright(engine: "RapidOCR", image: "numpy.ndarray", box: list) -> bool:
    width = max(point[0] for point in box) - min(point[0] for point in box)
    height = max(point[1] for point in box) - min(point[1] for point in box)
    return width > height and not _turned(engine, image, box)


def _line_text(engine: "RapidOCR", image: "numpy.ndarray", line: list) -> str:
    box, text, _score, char_boxes, chars, _confidences = line
    if not _is_upright(engine, image, box):
        return text
    return _spaced(text, char_boxes, chars, _word_gaps(image, box))


def _paragraph_text(found: list) -> str:
    lines: list[str] = []
    bottom = None
    for box, text in found:
        top, low = min(point[1] for point in box), max(point[1] for point in box)
        if bottom is not None and top - bottom > PARAGRAPH_GAP * (low - top):
            lines.append("")
        lines.append(text)
        bottom = low
    return "\n".join(lines)


def _dpi(page: pymupdf.Page) -> int:
    return min(OCR_DPI, int(MAX_IMAGE_SIDE * POINTS_PER_INCH / max(page.rect.width, page.rect.height)))


def _recognize(raw_path: str, number: int) -> str:
    from rapidocr_onnxruntime import RapidOCR

    engine = RapidOCR(intra_op_num_threads=1, inter_op_num_threads=1)
    page = pymupdf.open(raw_path)[number - 1]
    pixmap = page.get_pixmap(dpi=_dpi(page), colorspace=pymupdf.csRGB, alpha=False)
    image = numpy.frombuffer(pixmap.samples, dtype=numpy.uint8).reshape(pixmap.height, pixmap.width, pixmap.n)
    found, _timing = engine(image, return_word_box=True)
    return _paragraph_text([(line[0], _line_text(engine, image, line)) for line in found or []])


if __name__ == "__main__":
    print(json.dumps(_recognize(sys.argv[1], int(sys.argv[2]))))
