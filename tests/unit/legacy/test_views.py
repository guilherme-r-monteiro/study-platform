import hashlib
import json
import sqlite3
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest

from organon.legacy.counts import VIEW_TABLES, table_counts, view_counts
from organon.legacy.register import register_legacy_subject

REPO_ROOT = Path(__file__).resolve().parents[3]
BUILDER = REPO_ROOT / "tools" / "fixtures" / "build_legacy_db.py"
EXPECTED_COUNTS = REPO_ROOT / "tests" / "fixtures" / "legacy" / "expected-counts.json"
VIEWS_WITH_ID = [name for name in VIEW_TABLES if name not in ("item_schedule", "pa_plan_day")]
FOUNDATION_TABLES = {"organon_migration", "migration_audit", "job", "param", "recall", "unit_schedule"}


def build_fixture(path: Path) -> Path:
    subprocess.run([sys.executable, str(BUILDER), str(path)], check=True)
    return path


def table_hashes(path: Path) -> dict[str, str]:
    conn = sqlite3.connect(path)
    try:
        names = [
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
            )
        ]
        return {
            name: hashlib.sha256(repr(conn.execute(f'SELECT * FROM "{name}" ORDER BY 1').fetchall()).encode()).hexdigest()
            for name in names
        }
    finally:
        conn.close()


@pytest.fixture
def legacy_db(tmp_path: Path) -> Path:
    return build_fixture(tmp_path / "legacy.sqlite")


@pytest.fixture
def registered(legacy_db: Path, tmp_path: Path) -> Iterator[sqlite3.Connection]:
    register_legacy_subject(tmp_path / "home", str(legacy_db), "PSCPP", "pt")
    conn = sqlite3.connect(legacy_db)
    yield conn
    conn.close()


def test_view_counts_equal_table_counts(registered: sqlite3.Connection) -> None:
    views = view_counts(registered)
    tables = table_counts(registered)
    assert views == json.loads(EXPECTED_COUNTS.read_text(encoding="utf-8"))
    for view, sources in VIEW_TABLES.items():
        assert views[view] == sum(tables[table] for table in sources), view


def test_ids_are_unique_per_view(registered: sqlite3.Connection) -> None:
    for view in VIEWS_WITH_ID:
        assert registered.execute(f'SELECT count(*) = count(DISTINCT id) FROM "{view}"').fetchone()[0] == 1, view
    assert registered.execute("SELECT count(*) = count(DISTINCT item_id) FROM item_schedule").fetchone()[0] == 1


def test_input_context_mapping(registered: sqlite3.Connection) -> None:
    rows = registered.execute(
        "SELECT r.origem, r.sessao, i.context FROM input AS i JOIN resposta AS r ON i.id = 'resposta:' || r.id"
    ).fetchall()
    assert sorted(context for origin, _, context in rows if origin == "planilha") == ["test"] * 5
    assert sorted(context for origin, session, context in rows if origin == "web" and session is None) == [
        "practice"
    ] * 3


def test_flagged_item_status(registered: sqlite3.Connection) -> None:
    flagged = registered.execute("SELECT id FROM item WHERE status = 'flagged'").fetchall()
    invalid = registered.execute("SELECT 'questao:' || questao FROM questao_invalida").fetchall()
    assert flagged == invalid
    assert len(flagged) == 1


def test_legacy_tables_unchanged(legacy_db: Path, tmp_path: Path) -> None:
    before = table_hashes(legacy_db)
    register_legacy_subject(tmp_path / "home", str(legacy_db), "PSCPP", "pt")
    after = table_hashes(legacy_db)
    assert {name: after[name] for name in before} == before
    assert set(after) - set(before) == FOUNDATION_TABLES - set(before)
