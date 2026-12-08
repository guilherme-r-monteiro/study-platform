import json
import sqlite3
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from organon.store.db import connect
from organon.store.migrations import migrate

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures" / "paths"
UNITS = (("u-parent", 0), ("u-a", 1), ("u-b", 1), ("u-c", 1))


def fixture_document(name: str) -> dict[str, Any]:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


@pytest.fixture
def conn(tmp_path: Path) -> Iterator[sqlite3.Connection]:
    database = connect(tmp_path / "subject.sqlite")
    migrate(database, tmp_path)
    database.execute(
        "INSERT INTO source (id, title, type, language, entered_at) VALUES ('src', 'S', 'text', 'es', '2026-12-01')"
    )
    database.executemany(
        "INSERT INTO unit (id, source_id, ordinal, title, structure_origin, locator_start_json, locator_end_json,"
        " words, is_leaf) VALUES (?, 'src', ?, ?, 'heading', '{}', '{}', 400, ?)",
        [(unit_id, ordinal, unit_id, is_leaf) for ordinal, (unit_id, is_leaf) in enumerate(UNITS)],
    )
    database.commit()
    yield database
    database.close()
