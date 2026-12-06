import re
import sqlite3
from datetime import UTC
from pathlib import Path

from organon import clock
from organon.store import backup

MIGRATIONS_DIR = Path(__file__).parent / "migrations"
BACKUP_TIME_FORMAT = "%Y%m%dT%H%M%S%fZ"
BOOKKEEPING_SQL = """
CREATE TABLE IF NOT EXISTS organon_migration (name TEXT PRIMARY KEY, applied_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS migration_audit (
    id INTEGER PRIMARY KEY, migration TEXT, table_name TEXT, rows_before INTEGER, rows_after INTEGER, at TEXT
);
"""
NAMED_TABLE = re.compile(
    r"\b(?:CREATE\s+TABLE(?:\s+IF\s+NOT\s+EXISTS)?|ALTER\s+TABLE|INSERT\s+(?:OR\s+\w+\s+)?INTO|UPDATE|DELETE\s+FROM)\s+([A-Za-z_][A-Za-z0-9_]*)",
    re.IGNORECASE,
)


def _table_exists(conn: sqlite3.Connection, table: str) -> bool:
    row = conn.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (table,)).fetchone()
    return row is not None


def _row_count(conn: sqlite3.Connection, table: str) -> int:
    if not _table_exists(conn, table):
        return 0
    return int(conn.execute(f'SELECT count(*) FROM "{table}"').fetchone()[0])


def _applied(conn: sqlite3.Connection) -> set[str]:
    if not _table_exists(conn, "organon_migration"):
        return set()
    return {row[0] for row in conn.execute("SELECT name FROM organon_migration")}


def _named_tables(sql: str) -> list[str]:
    return list(dict.fromkeys(match.lower() for match in NAMED_TABLE.findall(sql)))


def _pending(conn: sqlite3.Connection, migrations_dir: Path) -> list[Path]:
    applied = _applied(conn)
    return [path for path in sorted(migrations_dir.glob("[0-9][0-9][0-9][0-9]_*.sql")) if path.stem not in applied]


def _backup_path(subject_dir: Path, migration: Path) -> Path:
    stamp = clock.now().astimezone(UTC).strftime(BACKUP_TIME_FORMAT)
    return subject_dir / "backups" / f"{stamp}-before-{migration.stem[:4]}.sqlite"


def _apply(conn: sqlite3.Connection, migration: Path) -> None:
    sql = migration.read_text(encoding="utf-8")
    tables = _named_tables(sql)
    before = {table: _row_count(conn, table) for table in tables}
    try:
        conn.executescript(f"BEGIN;\n{sql}")
        at = clock.now().isoformat()
        conn.executemany(
            "INSERT INTO migration_audit (migration, table_name, rows_before, rows_after, at) VALUES (?, ?, ?, ?, ?)",
            [(migration.stem, table, before[table], _row_count(conn, table), at) for table in tables],
        )
        conn.execute("INSERT INTO organon_migration (name, applied_at) VALUES (?, ?)", (migration.stem, at))
        conn.commit()
    except BaseException:
        conn.rollback()
        raise


def _ensure_bookkeeping(conn: sqlite3.Connection) -> None:
    conn.executescript(BOOKKEEPING_SQL)


def migrate(conn: sqlite3.Connection, subject_dir: Path, migrations_dir: Path = MIGRATIONS_DIR) -> list[str]:
    pending = _pending(conn, migrations_dir)
    if not pending:
        return []
    backup.copy_and_check(conn, _backup_path(subject_dir, pending[0]))
    _ensure_bookkeeping(conn)
    for migration in pending:
        _apply(conn, migration)
    return [migration.stem for migration in pending]
