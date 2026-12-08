import io
from dataclasses import dataclass
from pathlib import Path

import pymupdf
from matplotlib import mathtext, rc_context
from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parents[2]
TARGET = ROOT / "tests" / "fixtures" / "formulas" / "formulas.pdf"
DRAWING = ROOT / "tests" / "fixtures" / "corpus" / "drawing.png"
PAGE_WIDTH, PAGE_HEIGHT = pymupdf.paper_size("a4")
MARGIN = 72.0
HEADING_FONT = "hebo"
BODY_FONT = "helv"
EMBEDDED_FONTS = (HEADING_FONT, BODY_FONT)
EMBEDDED_SUFFIX = "-embedded"
HEADING_SIZE = 16.0
BODY_SIZE = 11.0
LINE_HEIGHT = 16.0
GAP = 24.0
FORMULA_DPI = 220
FORMULA_FONT = "cm"
FORMULA_SIZE = 20.0
POINTS_PER_INCH = 72.0
DRAWING_WIDTH = 300.0
DRAWING_PADDING = 8
CAPTION = "Figura 1. Tres cajas y dos flechas"


@dataclass(frozen=True)
class Heading:
    text: str


@dataclass(frozen=True)
class Body:
    lines: tuple[str, ...]


@dataclass(frozen=True)
class Formula:
    latex: str


@dataclass(frozen=True)
class Drawing:
    caption: str


Block = Heading | Body | Formula | Drawing

PAGES: tuple[tuple[Block, ...], ...] = (
    (
        Heading("1 Energía"),
        Body(
            (
                "La energía de un cuerpo en reposo depende de su masa. La relación entre las dos",
                "magnitudes es una de las más conocidas de la física. La constante es la velocidad",
                "de la luz en el vacío. La ecuación siguiente expresa esta relación.",
            )
        ),
        Formula(r"E = mc^2"),
        Body(("Una masa pequeña equivale a una cantidad de energía muy grande.",)),
    ),
    (
        Heading("2 Fracciones e integrales"),
        Body(("Una fracción divide una cantidad en partes iguales. El cociente es el resultado.",)),
        Formula(r"\frac{a}{b} = c"),
        Body(("Una integral definida suma una función en un intervalo. Este es un ejemplo.",)),
        Formula(r"\int_0^1 x^2\,dx = \frac{1}{3}"),
        Body(("El dibujo siguiente muestra tres cajas unidas por dos flechas.",)),
        Drawing(CAPTION),
    ),
)


def _formula_png(latex: str) -> bytes:
    buffer = io.BytesIO()
    with rc_context({"mathtext.fontset": FORMULA_FONT}):
        mathtext.math_to_image(f"${latex}$", buffer, dpi=FORMULA_DPI, format="png")
    return buffer.getvalue()


def _drawing_without_margins() -> bytes:
    image = Image.open(DRAWING).convert("RGB")
    left, top, right, bottom = ImageChops.invert(image.convert("L")).getbbox()
    cropped = image.crop(
        (left - DRAWING_PADDING, top - DRAWING_PADDING, right + DRAWING_PADDING, bottom + DRAWING_PADDING)
    )
    buffer = io.BytesIO()
    cropped.save(buffer, "PNG")
    return buffer.getvalue()


def _centered(width: float, top: float, height: float) -> pymupdf.Rect:
    left = (PAGE_WIDTH - width) / 2
    return pymupdf.Rect(left, top, left + width, top + height)


def _draw(page: pymupdf.Page, block: Block, top: float) -> float:
    if isinstance(block, Heading):
        page.insert_text((MARGIN, top + HEADING_SIZE), block.text, fontname=HEADING_FONT + EMBEDDED_SUFFIX, fontsize=HEADING_SIZE)
        return top + HEADING_SIZE + GAP
    if isinstance(block, Body):
        for index, line in enumerate(block.lines):
            baseline = top + BODY_SIZE + index * LINE_HEIGHT
            page.insert_text((MARGIN, baseline), line, fontname=BODY_FONT + EMBEDDED_SUFFIX, fontsize=BODY_SIZE)
        return top + len(block.lines) * LINE_HEIGHT + GAP
    if isinstance(block, Formula):
        image = _formula_png(block.latex)
        pixels = pymupdf.Pixmap(image)
        scale = POINTS_PER_INCH / FORMULA_DPI * FORMULA_SIZE / BODY_SIZE
        width, height = pixels.width * scale, pixels.height * scale
        page.insert_image(_centered(width, top, height), stream=image)
        return top + height + GAP
    drawing = _drawing_without_margins()
    pixels = pymupdf.Pixmap(drawing)
    area = _centered(DRAWING_WIDTH, top, DRAWING_WIDTH * pixels.height / pixels.width)
    page.insert_image(area, stream=drawing)
    page.insert_text((area.x0, area.y1 + LINE_HEIGHT), block.caption, fontname=BODY_FONT + EMBEDDED_SUFFIX, fontsize=BODY_SIZE)
    return area.y1 + LINE_HEIGHT + GAP


def _embed_fonts(page: pymupdf.Page) -> None:
    for name in EMBEDDED_FONTS:
        page.insert_font(fontname=name + EMBEDDED_SUFFIX, fontbuffer=pymupdf.Font(name).buffer)


def build(target: Path) -> None:
    document = pymupdf.open()
    for blocks in PAGES:
        page = document.new_page(width=PAGE_WIDTH, height=PAGE_HEIGHT)
        _embed_fonts(page)
        top = MARGIN
        for block in blocks:
            top = _draw(page, block, top)
    document.subset_fonts()
    document.set_metadata({})
    document.save(target, garbage=4, deflate=True, no_new_id=True)
    document.close()


if __name__ == "__main__":
    build(TARGET)
