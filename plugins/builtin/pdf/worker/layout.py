import pymupdf
import pymupdf4llm

LONG_BLOCK_CHARS = 80
LEFT_LIMIT = 0.55
RIGHT_LIMIT = 0.45
BLOCKS_PER_COLUMN = 2
BATCH_PAGES = 50


def is_two_column(page: pymupdf.Page) -> bool:
    width = page.rect.width
    blocks = [block for block in page.get_text("blocks") if len(block[4]) > LONG_BLOCK_CHARS]
    left = sum(block[2] < width * LEFT_LIMIT for block in blocks)
    right = sum(block[0] > width * RIGHT_LIMIT for block in blocks)
    return left >= BLOCKS_PER_COLUMN and right >= BLOCKS_PER_COLUMN


def _markdown(doc: pymupdf.Document, pages: list[int], layout_mode: bool) -> dict[int, str]:
    pymupdf4llm.use_layout(layout_mode)
    options = {"use_ocr": False} if layout_mode else {}
    texts: dict[int, str] = {}
    for start in range(0, len(pages), BATCH_PAGES):
        batch = pages[start : start + BATCH_PAGES]
        chunks = pymupdf4llm.to_markdown(doc, pages=batch, page_chunks=True, show_progress=False, **options)
        texts |= {index: chunk["text"] for index, chunk in zip(batch, chunks, strict=True)}
    return texts


def page_texts(doc: pymupdf.Document) -> dict[int, str]:
    columns = [index for index in range(doc.page_count) if is_two_column(doc[index])]
    plain = sorted(set(range(doc.page_count)) - set(columns))
    return _markdown(doc, plain, False) | _markdown(doc, columns, True)
