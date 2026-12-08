import re
from collections import Counter

import pymupdf

EDGE_SHARE = 0.08
MIN_REPEATS = 3
REPEAT_PAGE_SHARE = 5
PRINTED_NUMBER = re.compile(r"^\s*(?:page\s+|p\.\s*|[–-]\s*)?(\d{1,4}(?:\s?[-–]\s?\d{1,3})?)(?:\s*[–-])?\s*$", re.IGNORECASE)
NUMBER_ONLY = re.compile(r"^[\d\s\-–—|.]+$")


def line_key(text: str) -> str:
    return re.sub(r"[\W_]+", "", text.casefold())


def edge_lines(page: pymupdf.Page) -> list[str]:
    height = page.rect.height
    return [
        text
        for block in page.get_text("dict")["blocks"]
        for line in block.get("lines", [])
        if (line["bbox"][3] < EDGE_SHARE * height or line["bbox"][1] > (1 - EDGE_SHARE) * height)
        and (text := "".join(span["text"] for span in line["spans"]).strip())
    ]


def page_label(pdf_label: str, edges: list[str]) -> str | None:
    if pdf_label:
        return pdf_label
    for line in edges:
        if match := PRINTED_NUMBER.match(line):
            return re.sub(r"\s", "", match.group(1)).replace("–", "-")
    return None


def noise_keys(edges: dict[int, list[str]]) -> dict[int, set[str]]:
    repeats = Counter(shape for lines in edges.values() for shape in {re.sub(r"\d+", "#", line) for line in lines})
    threshold = max(MIN_REPEATS, len(edges) // REPEAT_PAGE_SHARE)
    return {
        page: {
            line_key(line)
            for line in lines
            if NUMBER_ONLY.match(line) or PRINTED_NUMBER.match(line) or repeats[re.sub(r"\d+", "#", line)] >= threshold
        }
        for page, lines in edges.items()
    }
