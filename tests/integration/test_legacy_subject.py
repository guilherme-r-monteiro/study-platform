import sqlite3
import subprocess
import sys
from pathlib import Path

from fastapi.testclient import TestClient

from organon.api.app import create_app
from pscpp import db
from organon.settings import Settings
from organon.store.backup import integrity_check

REPO_ROOT = Path(__file__).resolve().parents[2]
BUILDER = REPO_ROOT / "tools" / "fixtures" / "build_legacy_db.py"


def build_fixture(path: Path) -> Path:
    subprocess.run([sys.executable, str(BUILDER), str(path)], check=True)
    return path


def register(client: TestClient, db_path: Path) -> dict[str, object]:
    response = client.post(
        "/api/v1/register_legacy_subject", json={"db_path": str(db_path), "title": "PSCPP", "language": "pt"}
    )
    assert response.status_code == 200, response.text
    return response.json()


def migration_rows(db_path: Path) -> list[tuple[str, str]]:
    conn = sqlite3.connect(db_path)
    try:
        return conn.execute("SELECT name, applied_at FROM organon_migration ORDER BY name").fetchall()
    finally:
        conn.close()


def test_register_twice_is_idempotent(settings: Settings, tmp_path: Path) -> None:
    db_path = build_fixture(tmp_path / "legacy.sqlite")
    client = TestClient(create_app(settings))
    first = register(client, db_path)
    assert first["subject_id"] == "pscpp"
    assert first["already_registered"] is False
    assert "unit" in first["views"]
    rows = migration_rows(db_path)
    assert [name for name, _ in rows] == ["0001_foundation", "L001_phase_a_views", "L002_unit_recall"]
    second = register(client, db_path)
    assert second["already_registered"] is True
    assert migration_rows(db_path) == rows
    subjects = client.post("/api/v1/list_subjects", json={}).json()["subjects"]
    assert [s["subject_id"] for s in subjects] == ["pscpp"]
    counts = client.post("/api/v1/get_legacy_counts", json={"subject_id": "pscpp"}).json()
    assert counts["views"]["unit"] == counts["tables"]["biblio_secao"] == 4


def test_backup_before_views(settings: Settings, tmp_path: Path) -> None:
    db_path = build_fixture(tmp_path / "legacy.sqlite")
    register(TestClient(create_app(settings)), db_path)
    backups = list((settings.home / "subjects" / "pscpp" / "backups").iterdir())
    assert len(backups) == 1
    assert integrity_check(backups[0]) == "ok"
    conn = sqlite3.connect(backups[0])
    try:
        assert conn.execute("SELECT count(*) FROM sqlite_master WHERE type = 'view' AND name = 'unit'").fetchone()[0] == 0
    finally:
        conn.close()
    assert not (settings.home / "subjects" / "pscpp" / "subject.sqlite").exists()


def test_no_unit_schedule_for_legacy_subject(settings: Settings, tmp_path: Path) -> None:
    db_path = build_fixture(tmp_path / "legacy.sqlite")
    register(TestClient(create_app(settings)), db_path)
    conn = sqlite3.connect(db_path)
    try:
        exists = conn.execute("SELECT 1 FROM sqlite_master WHERE name = 'unit_schedule'").fetchone()
        assert exists is None or conn.execute("SELECT count(*) FROM unit_schedule").fetchone()[0] == 0
    finally:
        conn.close()


def test_existing_code_still_migrates(settings: Settings, tmp_path: Path) -> None:
    db_path = build_fixture(tmp_path / "legacy.sqlite")
    register(TestClient(create_app(settings)), db_path)
    conn = db.conectar(db_path)
    try:
        db.migrar(conn)
    finally:
        conn.close()


def test_unknown_legacy_subject_is_404(settings: Settings) -> None:
    response = TestClient(create_app(settings)).post("/api/v1/get_legacy_counts", json={"subject_id": "pscpp"})
    assert response.status_code == 404
    assert response.json()["errors"][0]["code"] == "unknown_subject"


def test_relative_db_path_is_rejected(settings: Settings) -> None:
    response = TestClient(create_app(settings)).post(
        "/api/v1/register_legacy_subject", json={"db_path": "legacy.sqlite", "title": "PSCPP", "language": "pt"}
    )
    assert response.status_code == 422
    assert response.json()["errors"][0]["field"] == "db_path"
