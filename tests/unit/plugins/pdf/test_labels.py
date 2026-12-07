import pymupdf
from labels import edge_lines, page_label


def page_with_footer(footer: str) -> pymupdf.Page:
    doc = pymupdf.open()
    page = doc.new_page(width=420, height=595)
    page.insert_text((60, 200), "A body line with the year 1605", fontsize=11)
    page.insert_text((200, 570), footer, fontsize=11)
    return page


def test_printed_label_from_footer() -> None:
    page = page_with_footer("17")
    assert page_label(page.get_label(), edge_lines(page)) == "17"


def test_pdf_page_label_wins() -> None:
    assert page_label("iv", ["17"]) == "iv"


def test_chapter_page_label_and_no_label() -> None:
    assert page_label("", ["NAVIGATION", "3-16"]) == "3-16"
    assert page_label("", ["NAVIGATION"]) is None
