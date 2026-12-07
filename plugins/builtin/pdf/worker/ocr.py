import json
import os
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

import pymupdf

MIN_TEXT_CHARS = 40
OCR_DPI = 200
MAX_IMAGE_SIDE = 1700
POINTS_PER_INCH = 72
PARAGRAPH_GAP = 0.8
CHILD_ENV = {"MALLOC_ARENA_MAX": "1", "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "OPENCV_FOR_THREADS_NUM": "1"}


class OcrFailed(RuntimeError):
    pass


def ocr_missing(texts: dict[int, str], run: Callable[[list[int]], dict[int, str]]) -> dict[int, str]:
    pages = sorted(page for page, text in texts.items() if len(text.strip()) < MIN_TEXT_CHARS)
    return run(pages) if pages else {}


def run_ocr(raw_path: str, pages: list[int]) -> dict[int, str]:
    done = subprocess.run(
        [sys.executable, "-I", "-B", str(Path(__file__).resolve()), raw_path],
        input=json.dumps(pages),
        env=os.environ | CHILD_ENV,
        capture_output=True,
        encoding="utf-8",
        check=False,
    )
    if done.returncode != 0:
        raise OcrFailed(done.stderr.strip()[-500:])
    return {int(page): text for page, text in json.loads(done.stdout.splitlines()[-1]).items()}


def _paragraph_text(found: list) -> str:
    lines: list[str] = []
    bottom = None
    for box, text, _score in found:
        top, low = min(point[1] for point in box), max(point[1] for point in box)
        if bottom is not None and top - bottom > PARAGRAPH_GAP * (low - top):
            lines.append("")
        lines.append(text)
        bottom = low
    return "\n".join(lines)


def _dpi(page: pymupdf.Page) -> int:
    return min(OCR_DPI, int(MAX_IMAGE_SIDE * POINTS_PER_INCH / max(page.rect.width, page.rect.height)))


def _recognize(raw_path: str, pages: list[int]) -> dict[int, str]:
    import numpy
    from rapidocr_onnxruntime import RapidOCR

    engine = RapidOCR(intra_op_num_threads=1, inter_op_num_threads=1)
    doc = pymupdf.open(raw_path)
    texts: dict[int, str] = {}
    for page in pages:
        pixmap = doc[page - 1].get_pixmap(dpi=_dpi(doc[page - 1]), colorspace=pymupdf.csRGB, alpha=False)
        image = numpy.frombuffer(pixmap.samples, dtype=numpy.uint8).reshape(pixmap.height, pixmap.width, pixmap.n)
        found, _timing = engine(image)
        texts[page] = _paragraph_text(found or [])
    return texts


if __name__ == "__main__":
    print(json.dumps(_recognize(sys.argv[1], json.load(sys.stdin))))
