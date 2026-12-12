from pathlib import Path

from organon.engine.legacy_unit_seed import LEGACY_PATH_ID, normalized_recall, seed_from_cycles
from organon.legacy.register import migrate_legacy
from organon.store.db import connect


def _legacy(tmp_path: Path):
    conn = connect(tmp_path / "legacy.sqlite")
    conn.execute("CREATE TABLE giro_evento (id INTEGER PRIMARY KEY, topico INTEGER, data TEXT, recall REAL)")
    conn.execute("CREATE TABLE topico_secao (topico INTEGER, secao INTEGER)")
    migrate_legacy(conn, tmp_path)
    return conn


def test_seed_from_cycles_one_row_per_unit(tmp_path: Path) -> None:
    conn = _legacy(tmp_path)
    conn.executemany("INSERT INTO topico_secao VALUES (?, ?)", [(10, 1), (10, 2), (20, 3)])
    conn.executemany(
        "INSERT INTO giro_evento (topico, data, recall) VALUES (?, ?, ?)",
        [(10, "2026-11-01", 0.6), (10, "2026-11-08", 0.85), (20, "2026-11-02", 70), (20, "2026-11-20", 95)],
    )
    assert seed_from_cycles(conn) == 3
    rows = conn.execute("SELECT unit_id, last_recall FROM unit_schedule WHERE path_id = ? ORDER BY unit_id", (LEGACY_PATH_ID,)).fetchall()
    assert [row["unit_id"] for row in rows] == ["bs:1", "bs:2", "bs:3"]
    assert rows[2]["last_recall"].startswith("2026-11-20")


def test_percentages_are_divided() -> None:
    assert normalized_recall(85) == 0.85
    assert normalized_recall(0.85) == 0.85
