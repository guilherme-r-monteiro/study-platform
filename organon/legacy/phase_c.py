import hashlib
import re
import sqlite3
from collections import Counter
from datetime import UTC
from pathlib import Path

from pydantic import BaseModel

from organon import clock
from organon.errors import Conflict, ErrorCode, Forbidden, Invalid, NotFound
from organon.legacy import groups as g
from organon.legacy.checksum import rows_checksum
from organon.legacy.register import migrate_legacy
from organon.store import backup
from organon.store.db import connect

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
REAL_DATABASE = REPOSITORY_ROOT / "desempenho" / "desempenho.sqlite"
STATE_TABLE = "organon_phase_c_object"
STATE_SQL = f"CREATE TABLE IF NOT EXISTS {STATE_TABLE} (group_name TEXT NOT NULL, kind TEXT NOT NULL, name TEXT NOT NULL, sql TEXT)"
PHASE_A_KIND = "phase_a_view"
CREATED_KIND = "created_table"
MIGRATION_PREFIX = "phase_c_"
COPY_PREFIX = "copy_"
BACKUP_FOLDER = "backups"
BACKUP_TIME_FORMAT = "%Y%m%dT%H%M%S%fZ"
BUSY_TIMEOUT_MS = 5000
INTEGRITY_OK = "ok"
WRITE_CHECK_MARK = "organon-write-check"
NUMERIC_SHIFT = 1_000_000_000
LEGACY_PREFIX = "legacy_"


class TableCheck(BaseModel):
    name: str
    source: str
    source_rows: int
    copy_rows: int
    source_checksum: str
    copy_checksum: str
    ids_unique: bool

    def passed(self) -> bool:
        return (
            self.source_rows == self.copy_rows
            and self.source_checksum == self.copy_checksum
            and self.ids_unique
        )


class CopyReport(BaseModel):
    group: str
    backup: str
    tables: list[TableCheck]
    dropped_and_recreated: list[str]
    errors: list[str]
    ok: bool


class VerifyReport(BaseModel):
    group: str
    tables: list[TableCheck]
    ok: bool


class DependentView(BaseModel):
    name: str
    sees_row: bool


class WriteCheck(BaseModel):
    view: str
    trigger_ok: bool
    new_table_has_row: bool
    dependent_views: list[DependentView]


class WriteCheckReport(BaseModel):
    group: str
    checks: list[WriteCheck]

    def passed(self) -> bool:
        return all(
            c.trigger_ok
            and c.new_table_has_row
            and all(d.sees_row for d in c.dependent_views)
            for c in self.checks
        )


class UndoReport(BaseModel):
    group: str
    ok: bool


class TableCount(BaseModel):
    name: str
    rows: int


class GroupPlan(BaseModel):
    group: str
    state: str
    tables: list[TableCount]


class PlanReport(BaseModel):
    groups: list[GroupPlan]


class SchemaObject(BaseModel):
    type: str
    name: str
    sql: str


def guard_database(path: Path, test_mode: bool) -> None:
    if not path.is_file():
        raise NotFound(ErrorCode.FILE_NOT_FOUND, f"no database file at {path}", "db")
    if test_mode and path.resolve() == REAL_DATABASE.resolve():
        raise Forbidden(
            ErrorCode.REAL_DATABASE_REFUSED,
            "the real database is refused under a test",
            "db",
        )


def _sha256(text: object) -> str | None:
    return (
        None if text is None else hashlib.sha256(str(text).encode("utf-8")).hexdigest()
    )


def open_database(path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(f"file:{path}?mode=rw", uri=True, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute(f"PRAGMA busy_timeout = {BUSY_TIMEOUT_MS}")
    conn.execute("PRAGMA foreign_keys = OFF")
    conn.create_function(g.SHA256_FUNCTION, 1, _sha256, deterministic=True)
    return conn


def _group(name: str) -> g.GroupSpec:
    group = g.group_named(name)
    if group is None:
        raise Invalid(
            ErrorCode.UNKNOWN_GROUP,
            f"no group {name}; groups are {', '.join(g.GROUP_NAMES)}",
            "group",
        )
    return group


def _object_type(conn: sqlite3.Connection, name: str) -> str | None:
    row = conn.execute(
        "SELECT type FROM sqlite_master WHERE name = ?", (name,)
    ).fetchone()
    return None if row is None else str(row[0])


def copied_groups(conn: sqlite3.Connection) -> list[str]:
    if _object_type(conn, "organon_migration") is None:
        return []
    names = {row[0] for row in conn.execute("SELECT name FROM organon_migration")}
    return [group for group in g.GROUP_NAMES if MIGRATION_PREFIX + group in names]


def _unique_sets(
    conn: sqlite3.Connection, table: str, primary: str
) -> tuple[tuple[str, ...], ...]:
    sets = []
    for index in conn.execute(f"PRAGMA index_list('{table}')").fetchall():
        columns = tuple(
            row["name"] for row in conn.execute(f"PRAGMA index_info('{index['name']}')")
        )
        if index["unique"] and index["origin"] == "u" and columns != (primary,):
            sets.append(columns)
    return tuple(sets)


def _plain_indexes(
    conn: sqlite3.Connection, table: str
) -> tuple[tuple[str, tuple[str, ...]], ...]:
    plain = []
    for index in conn.execute(f"PRAGMA index_list('{table}')").fetchall():
        columns = tuple(
            row["name"] for row in conn.execute(f"PRAGMA index_info('{index['name']}')")
        )
        if not index["unique"] and index["origin"] == "c" and all(columns):
            plain.append((str(index["name"]), columns))
    return tuple(plain)


def read_old_table(conn: sqlite3.Connection, table: str, as_name: str) -> g.OldTable:
    info = conn.execute(f"PRAGMA table_info('{table}')").fetchall()
    primary_count = sum(1 for row in info if row["pk"])
    columns = tuple(
        g.OldColumn(
            name=row["name"],
            not_null=bool(row["notnull"]),
            default=row["dflt_value"],
            primary=bool(row["pk"]),
            integer_primary=bool(row["pk"])
            and primary_count == 1
            and row["type"].upper() == "INTEGER",
        )
        for row in info
    )
    sql = conn.execute(
        "SELECT sql FROM sqlite_master WHERE name = ?", (table,)
    ).fetchone()[0]
    primary = next(column.name for column in columns if column.primary)
    return g.OldTable(
        name=as_name,
        columns=columns,
        unique_sets=_unique_sets(conn, table, primary),
        plain_indexes=_plain_indexes(conn, table),
        autoincrement="AUTOINCREMENT" in sql.upper(),
    )


def _rows(conn: sqlite3.Connection, sql: str) -> list[dict[str, object]]:
    return [dict(row) for row in conn.execute(sql)]


def _check_map(
    conn: sqlite3.Connection,
    group: g.GroupSpec,
    m: g.TableMap,
    old: g.OldTable | None,
    source: str,
    copy: str,
) -> TableCheck:
    table = group.table(m.new)
    source_rows = _rows(conn, g.source_select(m, old, source))
    copy_rows = _rows(conn, g.copied_select(m, old, table, copy))
    keys = [row[table.key] for row in copy_rows]
    return TableCheck(
        name=m.new,
        source=m.old,
        source_rows=len(source_rows),
        copy_rows=len(copy_rows),
        source_checksum=rows_checksum(source_rows, table.key),
        copy_checksum=rows_checksum(copy_rows, table.key),
        ids_unique=len(keys) == len(set(keys)) and None not in keys,
    )


def _old_of(m: g.TableMap, olds: dict[str, g.OldTable]) -> g.OldTable | None:
    return olds.get(m.old) if m.role == g.MapRole.PRIMARY else None


def _source_of(m: g.TableMap, copied: bool) -> str:
    if m.source is not None:
        return m.source
    return g.legacy_name(m.old) if copied else m.old


def table_checks(
    conn: sqlite3.Connection,
    group: g.GroupSpec,
    olds: dict[str, g.OldTable],
    copied: bool,
    table_name: dict[str, str],
) -> list[TableCheck]:
    return [
        _check_map(
            conn, group, m, _old_of(m, olds), _source_of(m, copied), table_name[m.new]
        )
        for m in group.maps
    ]


def _target_key(conn: sqlite3.Connection, target: str) -> str:
    names = [row["name"] for row in conn.execute(f"PRAGMA table_info('{target}')")]
    return "item_id" if "item_id" in names and "id" not in names else "id"


def reference_errors(
    conn: sqlite3.Connection, group: g.GroupSpec, copy_name: dict[str, str]
) -> list[str]:
    errors = []
    for m in group.maps:
        table = group.table(m.new)
        for ref in m.references:
            missing = conn.execute(
                f"SELECT count(*) FROM {copy_name[m.new]} WHERE {g.copied_filter(m, table)} AND {ref.column} IS NOT NULL "
                f"AND {ref.column} NOT IN (SELECT {_target_key(conn, ref.target)} FROM {ref.target})"
            ).fetchone()[0]
            if missing:
                errors.append(
                    f"{missing} rows of {m.new} from {m.old} have a {ref.column} that is not in {ref.target}"
                )
    return errors


def _refuse_order(conn: sqlite3.Connection, group: g.GroupSpec) -> None:
    done = copied_groups(conn)
    if group.name in done:
        raise Conflict(
            ErrorCode.GROUP_ALREADY_COPIED,
            f"group {group.name} is already copied",
            "group",
        )
    before = g.previous_group(group)
    if before is not None and before.name not in done:
        raise Conflict(
            ErrorCode.GROUP_OUT_OF_ORDER,
            f"copy group {before.name} before group {group.name}",
            "group",
        )


def _backup_path(db_path: Path, group: g.GroupSpec) -> Path:
    stamp = clock.now().astimezone(UTC).strftime(BACKUP_TIME_FORMAT)
    return (
        db_path.parent / BACKUP_FOLDER / f"{stamp}-before-phase-c-{group.name}.sqlite"
    )


def ensure_phase_a(db_path: Path) -> None:
    conn = connect(db_path)
    try:
        migrate_legacy(conn, db_path.parent)
    finally:
        conn.close()


def dependents(
    conn: sqlite3.Connection, names: tuple[str, ...], exclude: set[str]
) -> list[SchemaObject]:
    pattern = re.compile(
        r"\b(" + "|".join(re.escape(name) for name in names) + r")\b", re.IGNORECASE
    )
    rows = conn.execute(
        "SELECT type, name, sql FROM sqlite_master WHERE type IN ('view', 'trigger') AND sql IS NOT NULL ORDER BY rowid"
    ).fetchall()
    return [
        SchemaObject(type=row["type"], name=row["name"], sql=row["sql"])
        for row in rows
        if row["name"] not in exclude and pattern.search(row["sql"])
    ]


def _drop(conn: sqlite3.Connection, objects: list[SchemaObject]) -> None:
    for item in objects:
        conn.execute(f'DROP {item.type.upper()} IF EXISTS "{item.name}"')


def _create(conn: sqlite3.Connection, objects: list[SchemaObject]) -> None:
    for item in objects:
        conn.execute(item.sql)


def _phase_a_objects(
    conn: sqlite3.Connection, group: g.GroupSpec
) -> list[SchemaObject]:
    rows = [
        conn.execute(
            "SELECT type, name, sql FROM sqlite_master WHERE name = ?", (n,)
        ).fetchone()
        for n in group.phase_a_views
    ]
    return [
        SchemaObject(type=r["type"], name=r["name"], sql=r["sql"])
        for r in rows
        if r is not None and r["type"] == "view"
    ]


def _olds_for(
    group: g.GroupSpec, table: g.NewTable, olds: dict[str, g.OldTable]
) -> tuple[g.OldTable, ...]:
    names = dict.fromkeys(
        m.old for m in group.maps if m.new == table.name and m.role == g.MapRole.PRIMARY
    )
    return tuple(olds[name] for name in names)


def _create_copies(
    conn: sqlite3.Connection, group: g.GroupSpec, olds: dict[str, g.OldTable]
) -> dict[str, str]:
    copy_name = {table.name: COPY_PREFIX + table.name for table in group.new_tables}
    for table in group.new_tables:
        conn.execute(f"DROP TABLE IF EXISTS {copy_name[table.name]}")
        conn.execute(
            g.copy_table_sql(
                copy_name[table.name], table, _olds_for(group, table, olds)
            )
        )
    for m in group.maps:
        table = group.table(m.new)
        conn.execute(
            g.copy_insert_sql(
                copy_name[m.new], m, _old_of(m, olds), table, _source_of(m, False)
            )
        )
    return copy_name


def _column_names(conn: sqlite3.Connection, table: str) -> list[str]:
    return [row["name"] for row in conn.execute(f"PRAGMA table_info('{table}')")]


def _place_table(conn: sqlite3.Connection, table: str, copy: str) -> bool:
    if _object_type(conn, table) != "table":
        conn.execute(f"ALTER TABLE {copy} RENAME TO {table}")
        return True
    present = set(_column_names(conn, table))
    columns = _column_names(conn, copy)
    for column in columns:
        if column not in present:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {column}")
    listed = ", ".join(columns)
    conn.execute(
        f"INSERT INTO {table} ({listed}) SELECT {listed} FROM {copy} ORDER BY rowid"
    )
    conn.execute(f"DROP TABLE {copy}")
    return False


def _remember(
    conn: sqlite3.Connection, group: g.GroupSpec, kind: str, name: str, sql: str | None
) -> None:
    conn.execute(
        f"INSERT INTO {STATE_TABLE} (group_name, kind, name, sql) VALUES (?, ?, ?, ?)",
        (group.name, kind, name, sql),
    )


def _switch(
    conn: sqlite3.Connection,
    group: g.GroupSpec,
    olds: dict[str, g.OldTable],
    copy_name: dict[str, str],
) -> list[str]:
    phase_a = _phase_a_objects(conn, group)
    found = dependents(conn, group.existing_tables(), {item.name for item in phase_a} | g.all_compat_names())
    _drop(conn, [*phase_a, *found])
    for old in group.existing_tables():
        conn.execute(f"ALTER TABLE {old} RENAME TO {g.legacy_name(old)}")
    for table in group.new_tables:
        if _place_table(conn, table.name, copy_name[table.name]):
            _remember(conn, group, CREATED_KIND, table.name, None)
        for old in _olds_for(group, table, olds):
            for statement in g.index_sql(table.name, old):
                conn.execute(statement)
    for statement in g.compat_sql(group, olds):
        conn.execute(statement)
    _create(conn, found)
    for item in phase_a:
        _remember(conn, group, PHASE_A_KIND, item.name, item.sql)
    return [item.name for item in found]


def _record(
    conn: sqlite3.Connection, group: g.GroupSpec, checks: list[TableCheck]
) -> None:
    at = clock.now().isoformat()
    migration = MIGRATION_PREFIX + group.name
    conn.executemany(
        "INSERT INTO migration_audit (migration, table_name, rows_before, rows_after, at) VALUES (?, ?, ?, ?, ?)",
        [
            (migration, f"{c.source}->{c.name}", c.source_rows, c.copy_rows, at)
            for c in checks
        ],
    )
    conn.execute(
        "INSERT INTO organon_migration (name, applied_at) VALUES (?, ?)",
        (migration, at),
    )


def _strip(name: str) -> str:
    return name.removeprefix(LEGACY_PREFIX)


def foreign_key_violations(conn: sqlite3.Connection) -> Counter[tuple[str, str]]:
    return Counter(
        (_strip(row[0]), _strip(row[2]))
        for row in conn.execute("PRAGMA foreign_key_check")
    )


def post_check_errors(
    conn: sqlite3.Connection, before: Counter[tuple[str, str]]
) -> list[str]:
    errors = []
    integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
    if integrity != INTEGRITY_OK:
        errors.append(f"integrity check gave {integrity}")
    added = foreign_key_violations(conn) - before
    errors += [
        f"{count} new foreign key violations in {table} -> {parent}"
        for (table, parent), count in added.items()
    ]
    return errors


def restore(backup_file: Path, db_path: Path) -> None:
    source = sqlite3.connect(backup_file)
    target = sqlite3.connect(db_path)
    try:
        source.backup(target)
    finally:
        source.close()
        target.close()


def _read_olds(
    conn: sqlite3.Connection, group: g.GroupSpec, copied: bool
) -> dict[str, g.OldTable]:
    return {
        old: read_old_table(conn, g.legacy_name(old) if copied else old, old)
        for old in group.existing_tables()
    }


def _rollback(conn: sqlite3.Connection) -> None:
    if conn.in_transaction:
        conn.execute("ROLLBACK")


def _copy_in_transaction(
    conn: sqlite3.Connection, group: g.GroupSpec, backup_file: Path
) -> CopyReport:
    olds = _read_olds(conn, group, copied=False)
    conn.execute("BEGIN IMMEDIATE")
    conn.execute(STATE_SQL)
    copy_name = _create_copies(conn, group, olds)
    checks = table_checks(conn, group, olds, False, copy_name)
    errors = reference_errors(conn, group, copy_name)
    errors += [
        f"table {c.name} from {c.source} does not match its source"
        for c in checks
        if not c.passed()
    ]
    if errors:
        _rollback(conn)
        return CopyReport(
            group=group.name,
            backup=str(backup_file),
            tables=checks,
            dropped_and_recreated=[],
            errors=errors,
            ok=False,
        )
    recreated = _switch(conn, group, olds, copy_name)
    _record(conn, group, checks)
    conn.execute("COMMIT")
    return CopyReport(
        group=group.name,
        backup=str(backup_file),
        tables=checks,
        dropped_and_recreated=recreated,
        errors=[],
        ok=True,
    )


def copy_group(db_path: Path, group_name: str) -> CopyReport:
    group = _group(group_name)
    ensure_phase_a(db_path)
    conn = open_database(db_path)
    try:
        _refuse_order(conn, group)
        backup_file = _backup_path(db_path, group)
        backup.copy_and_check(conn, backup_file)
        before = foreign_key_violations(conn)
        try:
            report = _copy_in_transaction(conn, group, backup_file)
        except BaseException:
            _rollback(conn)
            raise
        errors = post_check_errors(conn, before) if report.ok else []
    finally:
        conn.close()
    if errors:
        restore(backup_file, db_path)
        return report.model_copy(update={"errors": errors, "ok": False})
    return report


def _require_copied(conn: sqlite3.Connection, group: g.GroupSpec) -> None:
    if group.name not in copied_groups(conn):
        raise Conflict(
            ErrorCode.GROUP_NOT_COPIED, f"group {group.name} is not copied", "group"
        )


def verify_group(db_path: Path, group_name: str) -> VerifyReport:
    group = _group(group_name)
    conn = open_database(db_path)
    try:
        _require_copied(conn, group)
        olds = _read_olds(conn, group, copied=True)
        checks = table_checks(
            conn, group, olds, True, {t.name: t.name for t in group.new_tables}
        )
    finally:
        conn.close()
    return VerifyReport(
        group=group.name, tables=checks, ok=all(c.passed() for c in checks)
    )


def plan(db_path: Path) -> PlanReport:
    conn = open_database(db_path)
    try:
        done = set(copied_groups(conn))
        return PlanReport(groups=[_group_plan(conn, group, done) for group in g.GROUPS])
    finally:
        conn.close()


def _count(conn: sqlite3.Connection, name: str) -> int:
    if _object_type(conn, name) is None:
        return 0
    return int(conn.execute(f'SELECT count(*) FROM "{name}"').fetchone()[0])


def _group_plan(
    conn: sqlite3.Connection, group: g.GroupSpec, done: set[str]
) -> GroupPlan:
    return GroupPlan(
        group=group.name,
        state="copied" if group.name in done else "pending",
        tables=[
            TableCount(name=old, rows=_count(conn, old))
            for old in group.existing_tables()
        ],
    )


def _refuse_undo(conn: sqlite3.Connection, group: g.GroupSpec) -> None:
    done = copied_groups(conn)
    if not done or done[-1] != group.name:
        raise Conflict(
            ErrorCode.UNDO_NOT_ALLOWED,
            f"only the last copied group can be undone, not {group.name}",
            "group",
        )
    missing = [
        old
        for old in group.existing_tables()
        if _object_type(conn, g.legacy_name(old)) != "table"
    ]
    if missing:
        raise Conflict(
            ErrorCode.UNDO_NOT_ALLOWED,
            f"tables {', '.join(missing)} are no longer kept",
            "group",
        )


def _restore_rows(
    conn: sqlite3.Connection, group: g.GroupSpec, olds: dict[str, g.OldTable]
) -> None:
    for old in olds.values():
        m = next(
            m for m in group.maps if m.old == old.name and m.role == g.MapRole.PRIMARY
        )
        names = ", ".join(old.names())
        kept = ", ".join(g.kept(old.name, n) for n in old.names())
        conn.execute(f"DELETE FROM {g.legacy_name(old.name)}")
        conn.execute(
            f"INSERT INTO {g.legacy_name(old.name)} (rowid, {names}) SELECT {g.kept_rowid(old.name)}, {kept} "
            f"FROM {m.new} WHERE {g.marker(old.name)} = 1 ORDER BY rowid"
        )


def _state(
    conn: sqlite3.Connection, group: g.GroupSpec, kind: str
) -> list[sqlite3.Row]:
    return conn.execute(
        f"SELECT name, sql FROM {STATE_TABLE} WHERE group_name = ? AND kind = ? ORDER BY rowid",
        (group.name, kind),
    ).fetchall()


def _clear_new_tables(conn: sqlite3.Connection, group: g.GroupSpec) -> None:
    created = {row["name"] for row in _state(conn, group, CREATED_KIND)}
    for table in group.new_tables:
        if table.name in created:
            conn.execute(f"DROP TABLE {table.name}")
            continue
        for m in group.maps:
            if m.new == table.name:
                conn.execute(
                    f"DELETE FROM {table.name} WHERE {g.copied_filter(m, table)}"
                )
        for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'index' AND tbl_name = ? AND name LIKE ?",
            (table.name, f"{table.name}__%"),
        ).fetchall():
            conn.execute(f'DROP INDEX "{row[0]}"')


def _undo_in_transaction(conn: sqlite3.Connection, group: g.GroupSpec) -> None:
    olds = _read_olds(conn, group, copied=True)
    conn.execute("BEGIN IMMEDIATE")
    _restore_rows(conn, group, olds)
    compat = g.compat_names(group)
    for name in compat:
        conn.execute(
            f'DROP {"VIEW" if _object_type(conn, name) == "view" else "TRIGGER"} IF EXISTS "{name}"'
        )
    found = dependents(conn, group.existing_tables(), g.all_compat_names())
    _drop(conn, found)
    for old in group.existing_tables():
        conn.execute(f"ALTER TABLE {g.legacy_name(old)} RENAME TO {old}")
    phase_a = [
        SchemaObject(type="view", name=row["name"], sql=row["sql"])
        for row in _state(conn, group, PHASE_A_KIND)
    ]
    _clear_new_tables(conn, group)
    _create(conn, [*phase_a, *found])
    conn.execute(f"DELETE FROM {STATE_TABLE} WHERE group_name = ?", (group.name,))
    conn.execute(
        "DELETE FROM organon_migration WHERE name = ?", (MIGRATION_PREFIX + group.name,)
    )
    conn.execute("COMMIT")


def undo_group(db_path: Path, group_name: str) -> UndoReport:
    group = _group(group_name)
    conn = open_database(db_path)
    try:
        _refuse_undo(conn, group)
        before = foreign_key_violations(conn)
        try:
            _undo_in_transaction(conn, group)
        except BaseException:
            _rollback(conn)
            raise
        errors = post_check_errors(conn, before)
    finally:
        conn.close()
    return UndoReport(group=group.name, ok=not errors)


def _template(
    conn: sqlite3.Connection, m: g.TableMap, old: g.OldTable
) -> dict[str, object] | None:
    kept = ", ".join(f"{g.kept(old.name, n)} AS {n}" for n in old.names())
    row = conn.execute(
        f"SELECT {kept} FROM {m.new} WHERE {g.marker(old.name)} = 1 ORDER BY rowid DESC LIMIT 1"
    ).fetchone()
    return None if row is None else dict(row)


def _marked(value: object) -> object:
    if isinstance(value, str):
        return f"{value}:{WRITE_CHECK_MARK}"
    if isinstance(value, int | float):
        return value + NUMERIC_SHIFT
    return WRITE_CHECK_MARK


def _probe_row(
    conn: sqlite3.Connection, old: g.OldTable, template: dict[str, object]
) -> dict[str, object]:
    primary = old.primary()
    if primary.integer_primary:
        top = (
            conn.execute(f"SELECT max({primary.name}) FROM {old.name}").fetchone()[0]
            or 0
        )
        top = max(
            top,
            conn.execute(
                f"SELECT max({primary.name}) FROM {g.legacy_name(old.name)}"
            ).fetchone()[0]
            or 0,
        )
        changed = {primary.name: int(top) + 1}
    else:
        changed = {primary.name: f"{WRITE_CHECK_MARK}:{template[primary.name]}"}
    for columns in old.unique_sets:
        changed[columns[0]] = _marked(template[columns[0]])
    return {**template, **changed}


def _dependent_views(
    conn: sqlite3.Connection, group: g.GroupSpec, old: str
) -> list[SchemaObject]:
    return [
        item
        for item in dependents(conn, (old,), g.all_compat_names())
        if item.type == "view"
    ]


def _view_count(conn: sqlite3.Connection, name: str) -> int | None:
    try:
        return _count(conn, name)
    except sqlite3.Error:
        return None


def _sees_row(conn: sqlite3.Connection, view: SchemaObject, old: str, before: int | None, visible: bool) -> bool:
    after = _view_count(conn, view.name)
    if before is None or after is None:
        return False
    return after > before or (visible and _binds(view, old))


def _binds(view: SchemaObject, old: str) -> bool:
    return (
        re.search(rf"\b{re.escape(old)}\b", view.sql) is not None
        and g.legacy_name(old) not in view.sql
    )


def _probe(
    conn: sqlite3.Connection, group: g.GroupSpec, m: g.TableMap, old: g.OldTable
) -> WriteCheck:
    template = _template(conn, m, old)
    views = _dependent_views(conn, group, old.name)
    if template is None:
        return WriteCheck(
            view=old.name, trigger_ok=False, new_table_has_row=False, dependent_views=[]
        )
    row = _probe_row(conn, old, template)
    before = {view.name: _view_count(conn, view.name) for view in views}
    try:
        conn.execute(
            f"INSERT INTO {old.name} ({', '.join(row)}) VALUES ({', '.join('?' for _ in row)})",
            tuple(row.values()),
        )
        trigger_ok = True
    except sqlite3.Error:
        trigger_ok = False
    primary = old.primary().name
    has_row = (
        conn.execute(
            f"SELECT count(*) FROM {m.new} WHERE {g.marker(old.name)} = 1 AND {g.kept(old.name, primary)} = ?",
            (row[primary],),
        ).fetchone()[0]
        == 1
    )
    visible = (
        conn.execute(
            f"SELECT count(*) FROM {old.name} WHERE {primary} = ?", (row[primary],)
        ).fetchone()[0]
        == 1
    )
    return WriteCheck(
        view=old.name,
        trigger_ok=trigger_ok,
        new_table_has_row=has_row,
        dependent_views=[
            DependentView(name=view.name, sees_row=_sees_row(conn, view, old.name, before[view.name], visible))
            for view in views
        ],
    )


def write_check(db_path: Path, group_name: str) -> WriteCheckReport:
    group = _group(group_name)
    conn = open_database(db_path)
    try:
        _require_copied(conn, group)
        olds = _read_olds(conn, group, copied=True)
        conn.execute("BEGIN IMMEDIATE")
        try:
            checks = [
                _probe(conn, group, m, olds[m.old])
                for m in group.maps
                if m.role == g.MapRole.PRIMARY
            ]
        finally:
            _rollback(conn)
    finally:
        conn.close()
    return WriteCheckReport(group=group.name, checks=checks)
