import pymupdf
from layout import is_two_column, page_texts

COLUMN_BLOCKS = 3
FILLER = "words that fill the column with enough text to count as one block of the page. "


def two_column_pdf() -> pymupdf.Document:
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    for column, x in (("Left", 40), ("Right", 315)):
        for row in range(COLUMN_BLOCKS):
            top = 60 + row * 150
            page.insert_textbox((x, top, x + 240, top + 120), f"{column}{row} {FILLER * 3}", fontsize=10)
    return doc


def test_two_columns_read_left_then_right() -> None:
    doc = two_column_pdf()
    assert is_two_column(doc[0])
    text = page_texts(doc)[0]
    order = [text.index(f"{column}{row}") for column in ("Left", "Right") for row in range(COLUMN_BLOCKS)]
    assert order == sorted(order)


def test_one_column_page_is_not_two_column() -> None:
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_textbox((60, 60, 540, 400), FILLER * 8, fontsize=11)
    assert not is_two_column(page)
