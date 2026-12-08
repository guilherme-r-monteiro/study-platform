import json
from collections.abc import Callable
from pathlib import Path
from types import ModuleType

import pytest

from docling_stubs import PLUGIN, load_worker_module, stub_document


@pytest.fixture
def convert() -> ModuleType:
    return load_worker_module("convert")


@pytest.fixture
def mapped(convert: ModuleType, tmp_path: Path) -> Callable[..., list[dict]]:
    def run(items: list[dict], pages: int = 2, toc: tuple = (), inline_groups: tuple[str, ...] = ()) -> list[dict]:
        return convert.to_lines(stub_document(items, pages, inline_groups), "Notes", list(toc), {}, tmp_path)

    return run


@pytest.fixture
def stub_conversion() -> dict:
    return json.loads((PLUGIN / "fixtures" / "stub" / "formula.pdf.json").read_text(encoding="utf-8"))
