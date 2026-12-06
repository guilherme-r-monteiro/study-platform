from pathlib import Path

import pytest

from organon.errors import BackupFailed
from organon.store import backup
from organon.store.db import open_subject
from organon.store.migrations import migrate


def prepare(tmp_path: Path) -> tuple[Path, Path]:
    folder = tmp_path / "migrations"
    folder.mkdir()
    (folder / "0001_note.sql").write_text("CREATE TABLE note (id INTEGER PRIMARY KEY);\n")
    subject_dir = tmp_path / "home" / "subjects" / "s-00000001"
    subject_dir.mkdir(parents=True)
    return folder, subject_dir


def test_backup_before_migration_passes_integrity_check(tmp_path: Path) -> None:
    folder, subject_dir = prepare(tmp_path)
    conn = open_subject(tmp_path / "home", "s-00000001")
    migrate(conn, subject_dir, migrations_dir=folder)
    copies = sorted((subject_dir / "backups").glob("*-before-0001.sqlite"))
    assert len(copies) == 1
    assert backup.integrity_check(copies[0]) == "ok"


def test_failed_check_stops_migration(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    folder, subject_dir = prepare(tmp_path)
    conn = open_subject(tmp_path / "home", "s-00000001")
    monkeypatch.setattr(backup, "integrity_check", lambda path: "corrupt")
    with pytest.raises(BackupFailed):
        migrate(conn, subject_dir, migrations_dir=folder)
    tables = {row["name"] for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert "note" not in tables
