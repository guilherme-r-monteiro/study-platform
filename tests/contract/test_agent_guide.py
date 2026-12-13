import re
from pathlib import Path

from fastapi.testclient import TestClient

from organon.api.app import create_app
from organon.api.registry import OPERATIONS
from organon.settings import Settings

GUIDE = Path(__file__).resolve().parents[2] / "AGENT_GUIDE.md"
OPERATIONS_HEADING = "## Operations used"
OPERATION_LINE = re.compile(r"^- `([a-z_]+)`$")
BACKTICKED_NAME = re.compile(r"`([a-z]+(?:_[a-z]+)+)`")
BODY_SECTIONS = ("## Collect a corpus", "## Design a path", "## Write material", "## Continue later", "## Add a tool")


def _section(heading: str) -> str:
    text = GUIDE.read_text(encoding="utf-8")
    start = text.index(f"\n{heading}\n") + 1
    following = re.search(r"^## ", text[start + len(heading):], re.MULTILINE)
    return text[start:] if following is None else text[start : start + len(heading) + following.start()]


def _listed_operations() -> list[str]:
    lines = _section(OPERATIONS_HEADING).splitlines()[1:]
    return [OPERATION_LINE.fullmatch(line).group(1) for line in lines if line]


def test_each_named_operation_exists(settings: Settings) -> None:
    paths = TestClient(create_app(settings)).get("/api/v1/openapi.json").json()["paths"]
    missing = [name for name in _listed_operations() if f"/api/v1/{name}" not in paths]
    assert missing == []


def test_each_backticked_operation_in_body_is_listed() -> None:
    listed = set(_listed_operations())
    named = {name for heading in BODY_SECTIONS for name in BACKTICKED_NAME.findall(_section(heading))}
    assert sorted(name for name in named if name in OPERATIONS and name not in listed) == []


def test_operations_section_has_only_operation_lines() -> None:
    lines = [line for line in _section(OPERATIONS_HEADING).splitlines()[1:] if line]
    assert all(OPERATION_LINE.fullmatch(line) for line in lines)
    assert lines == sorted(lines)
