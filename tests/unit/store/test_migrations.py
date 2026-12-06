import sqlite3
from pathlib import Path

from organon.store.db import open_subject
from organon.store.migrations import migrate

FIRST = "CREATE TABLE note (id INTEGER PRIMARY KEY, text TEXT);\nINSERT INTO note (text) VALUES ('a');\n"
SECOND = "INSERT INTO note (text) VALUES ('b');\nINSERT INTO note (text) VALUES ('c');\n"


def write_migrations(folder: Path) -> Path:
    folder.mkdir()
    (folder / "0002_more.sql").write_text(SECOND)
    (folder / "0001_note.sql").write_text(FIRST)
    return folder


def open_fresh(home: Path) -> tuple[sqlite3.Connection, Path]:
    subject_dir = home / "subjects" / "s-00000001"
    subject_dir.mkdir(parents=True)
    return open_subject(home, "s-00000001"), subject_dir


def test_applies_pending_files_in_order_once(tmp_path: Path) -> None:
    folder = write_migrations(tmp_path / "migrations")
    conn, subject_dir = open_fresh(tmp_path / "home")
    first = migrate(conn, subject_dir, migrations_dir=folder)
    second = migrate(conn, subject_dir, migrations_dir=folder)
    assert first == ["0001_note", "0002_more"]
    assert second == []
    names = [row["name"] for row in conn.execute("SELECT name FROM organon_migration ORDER BY name")]
    assert names == ["0001_note", "0002_more"]
    assert conn.execute("SELECT count(*) FROM note").fetchone()[0] == 3


def test_writes_audit_rows(tmp_path: Path) -> None:
    folder = write_migrations(tmp_path / "migrations")
    conn, subject_dir = open_fresh(tmp_path / "home")
    migrate(conn, subject_dir, migrations_dir=folder)
    rows = conn.execute(
        "SELECT migration, table_name, rows_before, rows_after FROM migration_audit ORDER BY id"
    ).fetchall()
    assert [tuple(row) for row in rows] == [("0001_note", "note", 0, 1), ("0002_more", "note", 1, 3)]


def test_foundation_migration_creates_tables(tmp_path: Path) -> None:
    conn, subject_dir = open_fresh(tmp_path / "home")
    assert migrate(conn, subject_dir)[:1] == ["0001_foundation"]
    tables = {row["name"] for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert {"organon_migration", "migration_audit", "job", "param"} <= tables
