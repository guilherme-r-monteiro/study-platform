import os
import sqlite3
from pathlib import Path

from pydantic import BaseModel, Field, field_validator

from organon.api.registry import OpContext, operation
from organon.errors import Conflict, ErrorCode
from organon.legacy.counts import VIEW_TABLES
from organon.store import backup, migrations
from organon.store.db import connect, subject_dir
from organon.store.registry_file import RegistryFile, SubjectEntry, SubjectKind
from organon.store.subjects import SUBJECT_FOLDERS

LEGACY_SUBJECT_ID = "pscpp"
LEGACY_DB_ENV = "ORGANON_LEGACY_DB"
LEGACY_MIGRATIONS_DIR = Path(__file__).parent / "migrations"
FOUNDATION_MIGRATION = migrations.MIGRATIONS_DIR / "0001_foundation.sql"
ENVIRONMENT_TITLE = "Existing study platform"
ENVIRONMENT_LANGUAGE = "pt"
BCP47_PATTERN = r"^[A-Za-z]{2,8}(-[A-Za-z0-9]{1,8})*$"


def _default_db_path() -> str:
    return os.environ.get(LEGACY_DB_ENV, "")


class RegisterLegacyInput(BaseModel):
    db_path: str = Field(default_factory=_default_db_path)
    title: str = Field(min_length=1, max_length=200)
    language: str = Field(min_length=2, max_length=35, pattern=BCP47_PATTERN)

    @field_validator("db_path")
    @classmethod
    def _existing_absolute_file(cls, value: str) -> str:
        path = Path(value)
        if not value or not path.is_absolute():
            raise ValueError("db_path must be an absolute path")
        if not path.is_file():
            raise ValueError("db_path must name an existing file")
        return value


class RegisterLegacyOutput(BaseModel):
    subject_id: str
    views: list[str]
    already_registered: bool


def legacy_migrations() -> list[Path]:
    return [FOUNDATION_MIGRATION, *sorted(LEGACY_MIGRATIONS_DIR.glob("L[0-9][0-9][0-9]_*.sql"))]


def view_names(conn: sqlite3.Connection) -> list[str]:
    present = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'view'")}
    return [name for name in VIEW_TABLES if name in present]


def migrate_legacy(conn: sqlite3.Connection, folder: Path) -> list[str]:
    applied = migrations._applied(conn)
    pending = [path for path in legacy_migrations() if path.stem not in applied]
    if not pending:
        return []
    backup.copy_and_check(conn, migrations._backup_path(folder, pending[0]))
    migrations._ensure_bookkeeping(conn)
    for migration in pending:
        migrations._apply(conn, migration)
    return [migration.stem for migration in pending]


def _make_folders(folder: Path) -> None:
    for name in SUBJECT_FOLDERS:
        (folder / name).mkdir(parents=True, exist_ok=True)


def _existing_entry(registry: RegistryFile, db_path: str) -> SubjectEntry | None:
    entry = registry.find(LEGACY_SUBJECT_ID)
    if entry is not None and entry.db_path != db_path:
        raise Conflict(ErrorCode.DUPLICATE, f"subject {LEGACY_SUBJECT_ID} is registered with another db_path", "db_path")
    return entry


def register_legacy_subject(home: Path, db_path: str, title: str, language: str) -> RegisterLegacyOutput:
    registry = RegistryFile(home)
    existing = _existing_entry(registry, db_path)
    conn = connect(Path(db_path))
    try:
        folder = subject_dir(home, LEGACY_SUBJECT_ID)
        _make_folders(folder)
        migrate_legacy(conn, folder)
        views = view_names(conn)
    finally:
        conn.close()
    if existing is None:
        registry.add_subject(
            SubjectEntry(
                subject_id=LEGACY_SUBJECT_ID, title=title, language=language, kind=SubjectKind.LEGACY, db_path=db_path
            )
        )
    return RegisterLegacyOutput(subject_id=LEGACY_SUBJECT_ID, views=views, already_registered=existing is not None)


def register_from_environment(home: Path) -> RegisterLegacyOutput | None:
    db_path = _default_db_path()
    if not db_path:
        return None
    return register_legacy_subject(home, db_path, ENVIRONMENT_TITLE, ENVIRONMENT_LANGUAGE)


@operation("register_legacy_subject", who={"agent"}, writes=True)
def register_legacy_subject_op(body: RegisterLegacyInput, context: OpContext) -> RegisterLegacyOutput:
    return register_legacy_subject(context.settings.home, body.db_path, body.title, body.language)
