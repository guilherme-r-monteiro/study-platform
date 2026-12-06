import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from organon_worker import register

TITLE_MARK = "= "
ROOT_REF = "u0"


def _line_locator(start: int, end: int) -> dict:
    return {"line_start": start, "line_end": end}


def _unit(ref: str, parent_ref: str | None, ordinal: int, title: str, origin: str, start: int, end: int) -> dict:
    return {
        "kind": "unit",
        "ref": ref,
        "parent_ref": parent_ref,
        "ordinal": ordinal,
        "title": title,
        "structure_origin": origin,
        "locator_start": _line_locator(start, start),
        "locator_end": _line_locator(end, end),
    }


def _sections(lines: list[str], source_title: str) -> list[dict]:
    sections: list[dict] = []
    for number, line in enumerate(lines, start=1):
        if line.startswith(TITLE_MARK):
            sections.append({"title": line[len(TITLE_MARK):].strip(), "origin": "heading", "start": number, "lines": []})
            continue
        if not sections:
            sections.append({"title": source_title, "origin": "file_start", "start": number, "lines": []})
        sections[-1]["lines"].append((number, line))
    return sections


def _paragraphs(numbered_lines: list[tuple[int, str]]) -> list[tuple[int, int, str]]:
    paragraphs: list[tuple[int, int, str]] = []
    current: list[tuple[int, str]] = []
    for number, line in [*numbered_lines, (0, "")]:
        if line.strip():
            current.append((number, line.strip()))
        elif current:
            paragraphs.append((current[0][0], current[-1][0], "\n".join(text for _, text in current)))
            current = []
    return paragraphs


def _passages(unit_ref: str, numbered_lines: list[tuple[int, str]]) -> list[dict]:
    return [
        {"kind": "passage", "unit_ref": unit_ref, "ordinal": ordinal, "text": text, "locator": _line_locator(start, end), "ocr": False}
        for ordinal, (start, end, text) in enumerate(_paragraphs(numbered_lines))
    ]


def _section_end(section: dict) -> int:
    return section["lines"][-1][0] if section["lines"] else section["start"]


def INGEST(params: dict) -> list[dict]:
    lines = Path(params["raw_path"]).read_text(encoding="utf-8").splitlines()
    source_title = str(params.get("source", {}).get("title", ""))
    last_line = max(len(lines), 1)
    root = _unit(ROOT_REF, None, 0, source_title, "file", 1, last_line)
    sections = _sections(lines, source_title)
    if not any(section["origin"] == "heading" for section in sections):
        return [root, *_passages(ROOT_REF, [pair for section in sections for pair in section["lines"]])]
    output = [root]
    for ordinal, section in enumerate(sections):
        ref = f"u{ordinal + 1}"
        output.append(_unit(ref, ROOT_REF, ordinal, section["title"], section["origin"], section["start"], _section_end(section)))
        output.extend(_passages(ref, section["lines"]))
    return output


register("ingest", INGEST)
