import codecs
from collections.abc import Iterator
from dataclasses import dataclass

from lxml import html

HEADING_TAGS = {f"h{level}": level for level in range(1, 7)}
LIST_TAGS = ("ul", "ol")
SKIPPED_TAGS = ("script", "style", "template", "head", "svg", "img")
INLINE_TAGS = frozenset(
    "a abbr b bdi bdo br cite code data dfn em i kbd mark q ruby rp rt s samp small span strong sub sup time u var wbr".split()
)
INLINE_MARKS = {"em": "*", "i": "*", "strong": "**", "b": "**", "code": "`"}
NESTED_INDENT = "  "


@dataclass(frozen=True)
class Block:
    markdown: str
    ids: frozenset[str] = frozenset()
    level: int | None = None
    title: str = ""


def _is_element(node: html.HtmlElement) -> bool:
    return isinstance(node.tag, str)


def _inline(element: html.HtmlElement) -> str:
    parts = [element.text or ""]
    for child in element:
        if _is_element(child) and child.tag not in SKIPPED_TAGS and child.tag not in LIST_TAGS:
            parts.append(_marked(child))
        parts.append(child.tail or "")
    return "".join(parts)


def _marked(element: html.HtmlElement) -> str:
    if element.tag == "br":
        return " "
    text = _inline(element)
    mark = INLINE_MARKS.get(element.tag)
    if mark is None or not text.strip():
        return text
    return f"{mark}{text.strip()}{mark}"


def _clean(text: str) -> str:
    lines = (" ".join(line.split()) for line in text.split(" "))
    return "\n".join(line for line in lines if line)


def _list_lines(element: html.HtmlElement, depth: int) -> Iterator[str]:
    ordered = element.tag == "ol"
    for number, item in enumerate(element.iterchildren("li"), start=1):
        marker = f"{number}." if ordered else "-"
        yield f"{NESTED_INDENT * depth}{marker} {_clean(_inline(item)).replace(chr(10), ' ')}"
        for nested in item.iterchildren(*LIST_TAGS):
            yield from _list_lines(nested, depth + 1)


def _table(element: html.HtmlElement) -> str:
    rows = [
        [_clean(_inline(cell)).replace("\n", " ").replace("|", "\\|") for cell in row.iterchildren("th", "td")]
        for row in element.iter("tr")
    ]
    rows = [row for row in rows if row]
    if not rows:
        return ""
    width = max(len(row) for row in rows)
    lines = ["| " + " | ".join(row + [""] * (width - len(row))) + " |" for row in rows]
    return "\n".join([lines[0], "|" + "---|" * width, *lines[1:]])


def _leaf_markdown(element: html.HtmlElement) -> str:
    if element.tag in LIST_TAGS:
        return "\n".join(_list_lines(element, 0))
    if element.tag == "table":
        return _table(element)
    if element.tag == "pre":
        code = element.text_content().strip("\n")
        return f"```\n{code}\n```" if code.strip() else ""
    return _clean(_inline(element))


def _ids(element: html.HtmlElement) -> frozenset[str]:
    return frozenset(
        value for node in element.iter() if _is_element(node) for value in (node.get("id"), node.get("name")) if value
    )


def _is_container(element: html.HtmlElement) -> bool:
    if element.tag in HEADING_TAGS or element.tag in (*LIST_TAGS, "table", "pre", "p"):
        return False
    return any(_is_element(child) and child.tag not in (*INLINE_TAGS, *SKIPPED_TAGS) for child in element)


class _Walker:
    def __init__(self) -> None:
        self.blocks: list[Block] = []
        self._pending: frozenset[str] = frozenset()

    def emit(self, markdown: str, ids: frozenset[str] = frozenset(), level: int | None = None, title: str = "") -> None:
        if not markdown:
            self._pending |= ids
            return
        self.blocks.append(Block(markdown, self._pending | ids, level, title))
        self._pending = frozenset()

    def visit(self, element: html.HtmlElement) -> None:
        if element.tag in HEADING_TAGS:
            title = _clean(_inline(element)).replace("\n", " ")
            level = HEADING_TAGS[element.tag]
            self.emit(f"{'#' * level} {title}" if title else "", _ids(element), level, title)
        elif _is_container(element):
            self.walk(element)
        else:
            self.emit(_leaf_markdown(element), _ids(element))

    def walk(self, container: html.HtmlElement) -> None:
        self._pending |= frozenset(filter(None, [container.get("id")]))
        loose = [container.text or ""]
        for child in container:
            if _is_element(child) and child.tag in INLINE_TAGS:
                self._pending |= _ids(child)
                loose.append(_marked(child))
            elif _is_element(child) and child.tag not in SKIPPED_TAGS:
                self.emit(_clean("".join(loose)))
                loose = []
                self.visit(child)
            loose.append(child.tail or "")
        self.emit(_clean("".join(loose)))


def blocks_of(content: bytes) -> list[Block]:
    utf16 = content.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE))
    text = content.decode("utf-16" if utf16 else "utf-8-sig", errors="replace")
    parser = html.HTMLParser(encoding="utf-8")
    body = html.document_fromstring(text.encode("utf-8"), parser=parser).find("body")
    if body is None:
        return []
    walker = _Walker()
    walker.walk(body)
    return walker.blocks
