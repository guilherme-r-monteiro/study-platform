from headings import TextLine, find_headings

BODY = [TextLine(1, block, "A body line with enough words to set the median size.", 11.0, False) for block in range(10, 20)]


def levels(lines: list[TextLine], patterns: list[str] | None = None) -> list[tuple[str, int]]:
    return [(heading.title, heading.level) for heading in find_headings([*lines, *BODY], patterns or [])]


def test_bold_numbered_line_is_heading() -> None:
    assert levels([TextLine(1, 1, "1.1 Title", 11.0, True)]) == [("1.1 Title", 2)]


def test_large_font_is_heading() -> None:
    assert levels([TextLine(1, 1, "The sea", 16.0, False)]) == [("The sea", 1)]


def test_numbering_patterns_from_params() -> None:
    line = TextLine(1, 1, "Artículo 7", 11.0, True)
    assert levels([line], [r"^Artículo \d+"]) == [("Artículo 7", 1)]
    assert levels([line]) == []


def test_size_order_gives_level_and_wrapped_title_is_one_heading() -> None:
    lines = [
        TextLine(1, 1, "Capítulo 1", 16.0, True),
        TextLine(1, 2, "1.1", 13.0, True),
        TextLine(2, 3, "A very long", 16.0, True),
        TextLine(2, 3, "chapter title", 16.0, True),
        TextLine(2, 4, "17", 11.0, True),
    ]
    assert levels(lines) == [("Capítulo 1", 1), ("1.1", 2), ("A very long chapter title", 1)]
