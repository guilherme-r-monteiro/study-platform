import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from organon.errors import BackupFailed, Conflict, Forbidden
from organon.legacy import phase_c
from organon.legacy.groups import GROUP_NAMES
from organon.store import backup

REPO_ROOT = Path(__file__).resolve().parents[2]
BUILDER = REPO_ROOT / "tests" / "fixtures" / "legacy" / "build_legacy_db.py"
GROUP_TABLES = ("questao_invalida", "questao_feedback", "sessao", "sessao_estudo", "leitura")


def build_fixture(path: Path) -> Path:
    subprocess.run([sys.executable, str(BUILDER), str(path)], check=True)
    return path


@pytest.fixture
def legacy_db(tmp_path: Path) -> Path:
    return build_fixture(tmp_path / "legacy.sqlite")


def copy_all(db: Path) -> list[phase_c.CopyReport]:
    return [phase_c.copy_group(db, group) for group in GROUP_NAMES]


def object_types(db: Path, names: tuple[str, ...]) -> dict[str, str]:
    conn = sqlite3.connect(db)
    try:
        marks = ", ".join("?" for _ in names)
        return dict(conn.execute(f"SELECT name, type FROM sqlite_master WHERE name IN ({marks})", names).fetchall())
    finally:
        conn.close()


def test_copy_each_group_in_order(legacy_db: Path) -> None:
    reports = copy_all(legacy_db)
    assert [report.group for report in reports] == list(GROUP_NAMES)
    for report in reports:
        assert report.ok, report.errors
        assert report.tables
        for table in report.tables:
            assert table.source_rows == table.copy_rows > 0, table
            assert table.source_checksum == table.copy_checksum, table
            assert table.ids_unique, table
        assert Path(report.backup).is_file()
        assert backup.integrity_check(Path(report.backup)) == "ok"
    assert phase_c.plan(legacy_db).groups[-1].state == "copied"
    assert all(phase_c.verify_group(legacy_db, group).ok for group in GROUP_NAMES)


def test_group_out_of_order_refused(legacy_db: Path) -> None:
    phase_c.copy_group(legacy_db, "flags")
    phase_c.copy_group(legacy_db, "sessions")
    with pytest.raises(Conflict) as refused:
        phase_c.copy_group(legacy_db, "items")
    assert refused.value.code == "group_out_of_order"
    assert object_types(legacy_db, ("questao", "legacy_questao")) == {"questao": "table"}
    with pytest.raises(Conflict):
        phase_c.copy_group(legacy_db, "sessions")


def test_failed_backup_check_stops(legacy_db: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(backup, "integrity_check", lambda path: "*** in database main ***")
    with pytest.raises(BackupFailed):
        phase_c.copy_group(legacy_db, "flags")
    assert object_types(legacy_db, ("questao_invalida", "legacy_questao_invalida", "item_flag")) == {
        "questao_invalida": "table"
    }


def count(conn: sqlite3.Connection, sql: str) -> int:
    return int(conn.execute(sql).fetchone()[0])


def test_dependent_view_sees_new_rows(legacy_db: Path) -> None:
    phase_c.copy_group(legacy_db, "flags")
    phase_c.copy_group(legacy_db, "sessions")
    conn = sqlite3.connect(legacy_db)
    try:
        before = count(conn, "SELECT count(*) FROM atividade WHERE tipo = 'leitura'")
        conn.execute("INSERT INTO leitura (quando, secao, segundos, topico) VALUES ('2026-12-13 07:00:00', 1, 90, 532)")
        conn.execute("INSERT INTO sessao_estudo (topico, inicio) VALUES (532, '2026-12-13 07:00:00')")
        conn.commit()
        assert count(conn, "SELECT count(*) FROM atividade WHERE tipo = 'leitura'") == before + 1
        assert count(conn, "SELECT count(*) FROM activity WHERE at = '2026-12-13 07:00:00'") == 1
        new_session = conn.execute("SELECT id, concluiu_giro FROM sessao_estudo WHERE inicio = '2026-12-13 07:00:00'").fetchone()
        assert new_session == (4, 0)
        assert count(conn, "SELECT count(*) FROM session WHERE id = 'sessao_estudo:4'") == 1
    finally:
        conn.close()


def table_rows(db: Path, table: str) -> list[tuple[object, ...]]:
    conn = sqlite3.connect(db)
    try:
        return sorted(map(tuple, conn.execute(f"SELECT * FROM {table}").fetchall()), key=repr)
    finally:
        conn.close()


def test_undo_restores_legacy_tables(legacy_db: Path) -> None:
    phase_c.copy_group(legacy_db, "flags")
    phase_c.copy_group(legacy_db, "sessions")
    conn = sqlite3.connect(legacy_db)
    conn.execute("INSERT INTO sessao_estudo (topico, inicio, fim, segundos) VALUES (533, '2026-12-13 08:00:00', NULL, 60)")
    conn.execute("UPDATE sessao_estudo SET segundos = 99 WHERE id = 1")
    conn.execute("DELETE FROM leitura WHERE id = 2")
    conn.commit()
    after_writes = {table: table_rows(legacy_db, table) for table in GROUP_TABLES}
    conn.close()
    with pytest.raises(Conflict):
        phase_c.undo_group(legacy_db, "flags")
    assert phase_c.undo_group(legacy_db, "sessions").ok
    assert object_types(legacy_db, ("sessao", "sessao_estudo", "leitura", "legacy_sessao", "session")) == {
        "sessao": "table",
        "sessao_estudo": "table",
        "leitura": "table",
        "session": "view",
    }
    assert {table: table_rows(legacy_db, table) for table in GROUP_TABLES} == after_writes
    assert phase_c.copied_groups(sqlite3.connect(legacy_db)) == ["flags"]
    assert phase_c.copy_group(legacy_db, "sessions").ok


def test_no_unit_schedule_rows(legacy_db: Path) -> None:
    copy_all(legacy_db)
    conn = sqlite3.connect(legacy_db)
    try:
        assert count(conn, "SELECT count(*) FROM unit_schedule") == 0
    finally:
        conn.close()


def test_write_check_of_each_group(legacy_db: Path) -> None:
    copy_all(legacy_db)
    reports = {group: phase_c.write_check(legacy_db, group) for group in GROUP_NAMES}
    assert all(report.passed() for report in reports.values()), reports
    assert "atividade" in [view.name for check in reports["sessions"].checks for view in check.dependent_views]
    assert phase_c.verify_group(legacy_db, "sessions").ok


def test_real_database_refused_under_test(legacy_db: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(phase_c, "REAL_DATABASE", legacy_db)
    with pytest.raises(Forbidden):
        phase_c.guard_database(legacy_db, test_mode=True)
    phase_c.guard_database(legacy_db, test_mode=False)
