from dataclasses import dataclass, field
from enum import StrEnum


class MapRole(StrEnum):
    PRIMARY = "primary"
    DERIVED = "derived"
    COPY_ONLY = "copy_only"


@dataclass(frozen=True)
class NewTable:
    name: str
    key: str
    columns: tuple[str, ...]


@dataclass(frozen=True)
class Reference:
    column: str
    target: str
    only_prefix: str | None = None


@dataclass(frozen=True)
class TableMap:
    old: str
    new: str
    prefix: str
    columns: tuple[tuple[str, str], ...]
    role: MapRole = MapRole.PRIMARY
    source: str | None = None
    where: str | None = None
    trigger_key: str | None = None
    references: tuple[Reference, ...] = ()
    expose_rowid: bool = False

    def key_expression(self, table: NewTable) -> str:
        return dict(self.columns)[table.key]

    def owned(self) -> tuple[str, ...]:
        return tuple(column for column, _ in self.columns)


@dataclass(frozen=True)
class GroupSpec:
    name: str
    maps: tuple[TableMap, ...]
    phase_a_views: tuple[str, ...]
    new_tables: tuple[NewTable, ...] = field(default=())

    def existing_tables(self) -> tuple[str, ...]:
        return tuple(
            dict.fromkeys(m.old for m in self.maps if m.role == MapRole.PRIMARY)
        )

    def table(self, name: str) -> NewTable:
        return next(table for table in self.new_tables if table.name == name)


NEW_TABLES: dict[str, NewTable] = {
    table.name: table
    for table in (
        NewTable(
            "item_flag",
            "id",
            ("id", "item_id", "reason", "flagged_at", "handled_at", "action", "note"),
        ),
        NewTable(
            "session",
            "id",
            (
                "id",
                "path_id",
                "prepared_id",
                "device",
                "started_at",
                "ended_at",
                "active_seconds",
                "queue_json",
            ),
        ),
        NewTable("activity", "id", ("id", "session_id", "at", "kind")),
        NewTable(
            "item_schedule",
            "item_id",
            (
                "item_id",
                "fsrs_json",
                "due",
                "stability",
                "difficulty",
                "reps",
                "lapses",
                "last_review",
            ),
        ),
        NewTable(
            "input",
            "id",
            (
                "id",
                "session_id",
                "item_id",
                "unit_id",
                "kind",
                "context",
                "content_json",
                "variant_json",
                "plugin_version",
                "confidence",
                "started_at",
                "seconds",
            ),
        ),
        NewTable(
            "grade",
            "id",
            (
                "id",
                "input_id",
                "grader",
                "score",
                "rating",
                "steps_json",
                "criteria_json",
                "feedback",
                "comment",
                "graded_at",
            ),
        ),
        NewTable(
            "item",
            "id",
            (
                "id",
                "path_id",
                "unit_id",
                "type_id",
                "type_major",
                "body_json",
                "answer_json",
                "rubric_json",
                "media_json",
                "origin",
                "version",
                "status",
                "created_at",
                "retired_reason",
                "template_json",
            ),
        ),
        NewTable(
            "unit",
            "id",
            (
                "id",
                "source_id",
                "parent_id",
                "ordinal",
                "title",
                "structure_origin",
                "locator_start_json",
                "locator_end_json",
                "words",
                "seconds",
                "is_leaf",
                "retired_at",
            ),
        ),
        NewTable(
            "passage", "id", ("id", "unit_id", "ordinal", "text", "locator_json", "ocr")
        ),
        NewTable(
            "source",
            "id",
            (
                "id",
                "title",
                "type",
                "language",
                "origin_url",
                "origin_path",
                "entered_at",
                "sha256",
                "bytes",
                "raw_path",
                "parent_id",
                "license_note",
                "ingestor",
                "intake_job_id",
            ),
        ),
    )
}

SHA256_FUNCTION = "organon_sha256"
RATING_FROM_SCORE = (
    "CASE WHEN o.acerto >= 1 THEN 3 WHEN o.acerto <= 0 THEN 1 ELSE 2 END"
)
SESSION_OF_ANSWER = (
    "CASE WHEN o.sessao IS NULL THEN NULL ELSE 'sessao:' || o.sessao END"
)
ANSWER_CONTEXT = (
    "CASE WHEN o.origem = 'planilha' OR o.sessao IN (SELECT id FROM sessao WHERE tipo = 'simulado') "
    "THEN 'test' ELSE 'practice' END"
)

FLAGS = GroupSpec(
    name="flags",
    phase_a_views=("pa_item_flag",),
    new_tables=(NEW_TABLES["item_flag"],),
    maps=(
        TableMap(
            old="questao_invalida",
            new="item_flag",
            prefix="questao_invalida",
            columns=(
                ("id", "'questao_invalida:' || o.questao"),
                ("item_id", "'questao:' || o.questao"),
                ("reason", "'invalid'"),
                ("flagged_at", "o.desde"),
            ),
            references=(Reference("item_id", "item"),),
        ),
        TableMap(
            old="questao_feedback",
            new="item_flag",
            prefix="questao_feedback",
            columns=(
                ("id", "'questao_feedback:' || o.id"),
                ("item_id", "'questao:' || o.questao"),
                ("reason", "o.texto"),
                ("flagged_at", "o.criado_em"),
                ("handled_at", "o.processado_em"),
                ("action", "o.acao"),
            ),
            references=(Reference("item_id", "item"),),
        ),
    ),
)

SESSIONS = GroupSpec(
    name="sessions",
    phase_a_views=("session",),
    new_tables=(NEW_TABLES["session"], NEW_TABLES["activity"]),
    maps=(
        TableMap(
            old="sessao",
            new="session",
            prefix="sessao",
            columns=(
                ("id", "'sessao:' || o.id"),
                ("device", "'computer'"),
                ("started_at", "o.inicio"),
                ("ended_at", "o.fim"),
                ("queue_json", "o.questoes"),
            ),
        ),
        TableMap(
            old="sessao_estudo",
            new="session",
            prefix="sessao_estudo",
            columns=(
                ("id", "'sessao_estudo:' || o.id"),
                ("device", "'computer'"),
                ("started_at", "o.inicio"),
                ("ended_at", "o.fim"),
                ("active_seconds", "o.segundos"),
                ("queue_json", "'[]'"),
            ),
        ),
        TableMap(
            old="leitura",
            new="activity",
            prefix="leitura",
            columns=(
                ("id", "'leitura:' || o.id"),
                ("at", "o.quando"),
                ("kind", "'visible'"),
            ),
        ),
    ),
)

SCHEDULES_INPUTS = GroupSpec(
    name="schedules_inputs",
    phase_a_views=("item_schedule", "input", "pa_grade"),
    new_tables=(NEW_TABLES["item_schedule"], NEW_TABLES["input"], NEW_TABLES["grade"]),
    maps=(
        TableMap(
            old="card",
            new="item_schedule",
            prefix="card",
            columns=(("item_id", "'card:' || o.id"),),
        ),
        TableMap(
            old="card_estado",
            new="item_schedule",
            prefix="card",
            columns=(
                ("item_id", "'card:' || o.card"),
                ("fsrs_json", "o.fsrs"),
                ("due", "o.vence"),
                ("stability", "o.estabilidade"),
                ("difficulty", "o.dificuldade"),
                ("reps", "o.revisoes"),
                ("last_review", "o.ultima"),
            ),
        ),
        TableMap(
            old="resposta",
            new="input",
            prefix="resposta",
            columns=(
                ("id", "'resposta:' || o.id"),
                ("session_id", SESSION_OF_ANSWER),
                ("item_id", "'questao:' || o.questao"),
                ("kind", "'answer'"),
                ("context", ANSWER_CONTEXT),
                ("content_json", "json_object('answer', o.resposta)"),
                ("started_at", "o.data"),
                ("seconds", "o.tempo_s"),
            ),
            references=(
                Reference("session_id", "session"),
                Reference("item_id", "item"),
            ),
        ),
        TableMap(
            old="resposta",
            new="grade",
            prefix="resposta",
            role=MapRole.DERIVED,
            columns=(
                ("id", "'resposta:' || o.id"),
                ("input_id", "'resposta:' || o.id"),
                ("grader", "'rule'"),
                ("score", "o.acerto"),
                ("rating", RATING_FROM_SCORE),
                ("feedback", "''"),
                ("graded_at", "o.data"),
            ),
        ),
        TableMap(
            old="card_revisao",
            new="input",
            prefix="card_revisao",
            columns=(
                ("id", "'card_revisao:' || o.id"),
                ("session_id", SESSION_OF_ANSWER),
                ("item_id", "'card:' || o.card"),
                ("kind", "'rating'"),
                ("context", "'review'"),
                ("content_json", "json_object('rating', o.nota)"),
                ("started_at", "o.data"),
                ("seconds", "o.segundos"),
            ),
            references=(Reference("session_id", "session"),),
        ),
        TableMap(
            old="card_revisao",
            new="grade",
            prefix="card_revisao",
            role=MapRole.DERIVED,
            columns=(
                ("id", "'card_revisao:' || o.id"),
                ("input_id", "'card_revisao:' || o.id"),
                ("grader", "'self'"),
                ("score", "(o.nota - 1) / 3.0"),
                ("rating", "o.nota"),
                ("feedback", "''"),
                ("graded_at", "o.data"),
            ),
        ),
    ),
)

ITEMS = GroupSpec(
    name="items",
    phase_a_views=("item",),
    new_tables=(NEW_TABLES["item"],),
    maps=(
        TableMap(
            old="questao",
            new="item",
            prefix="questao",
            columns=(
                ("id", "'questao:' || o.id"),
                ("type_id", "'choice'"),
                ("type_major", "1"),
                ("body_json", "json_object('prompt', o.texto)"),
                ("answer_json", "json_object('key', o.gabarito)"),
                ("media_json", "'[]'"),
                (
                    "origin",
                    "CASE o.origem WHEN 'SP' THEN 'imported' WHEN 'IA' THEN 'agent' END",
                ),
                ("version", "1"),
                (
                    "status",
                    "CASE WHEN o.id IN (SELECT questao FROM questao_invalida) THEN 'flagged' ELSE 'active' END",
                ),
            ),
        ),
        TableMap(
            old="card",
            new="item",
            prefix="card",
            role=MapRole.COPY_ONLY,
            source="legacy_card",
            where="upper(o.tipo) = 'AUDIO'",
            columns=(
                ("id", "'card:' || o.id"),
                ("type_id", "'audio-clip'"),
                ("type_major", "1"),
                ("body_json", "json_object('ref', o.ref, 'trecho', o.trecho)"),
                ("answer_json", "'{}'"),
                ("media_json", "'[]'"),
                ("origin", "'imported'"),
                ("version", "1"),
                ("status", "CASE WHEN o.ativo = 0 THEN 'retired' ELSE 'active' END"),
                ("created_at", "o.criado_em"),
            ),
        ),
    ),
)

UNITS_PASSAGES = GroupSpec(
    name="units_passages",
    phase_a_views=("unit", "passage"),
    new_tables=(NEW_TABLES["unit"], NEW_TABLES["passage"]),
    maps=(
        TableMap(
            old="biblio_secao",
            new="unit",
            prefix="biblio_secao",
            columns=(
                ("id", "'biblio_secao:' || o.id"),
                ("source_id", "'ba:' || o.arquivo"),
                ("ordinal", "o.ordem"),
                ("title", "o.titulo"),
                ("structure_origin", "'heading'"),
                ("words", "CAST(o.chars / 6 AS INTEGER)"),
                ("is_leaf", "1"),
            ),
        ),
        TableMap(
            old="biblio_paragrafo",
            new="passage",
            prefix="biblio_paragrafo",
            columns=(
                ("id", "'biblio_paragrafo:' || o.id"),
                ("unit_id", "'biblio_secao:' || o.secao"),
                ("ordinal", "o.ordem"),
                ("text", "o.texto"),
                ("ocr", "0"),
            ),
        ),
        TableMap(
            old="janela",
            new="passage",
            prefix="janela",
            columns=(
                ("id", "'janela:' || o.id"),
                ("ordinal", "o.id"),
                ("text", "o.texto"),
                (
                    "locator_json",
                    "json_object('key', o.chave, 'start', o.inicio, 'end', o.fim)",
                ),
                ("ocr", "0"),
            ),
        ),
    ),
)

RECORDINGS = GroupSpec(
    name="recordings",
    phase_a_views=("source",),
    new_tables=(NEW_TABLES["source"],),
    maps=(
        TableMap(
            old="gravacao",
            new="source",
            prefix="gravacao",
            columns=(
                ("id", f"'gravacao:' || {SHA256_FUNCTION}(o.caminho)"),
                ("title", "o.nome"),
                ("type", "'audio'"),
                ("language", "'pt'"),
                ("origin_path", "o.caminho"),
                ("entered_at", "o.visto_em"),
                ("bytes", "o.bytes"),
            ),
            trigger_key="'gravacao:path:' || lower(hex(o.caminho))",
            expose_rowid=True,
        ),
    ),
)

GROUPS: tuple[GroupSpec, ...] = (
    FLAGS,
    SESSIONS,
    SCHEDULES_INPUTS,
    ITEMS,
    UNITS_PASSAGES,
    RECORDINGS,
)
GROUP_NAMES: tuple[str, ...] = tuple(group.name for group in GROUPS)


def group_named(name: str) -> GroupSpec | None:
    return next((group for group in GROUPS if group.name == name), None)


def previous_group(group: GroupSpec) -> GroupSpec | None:
    index = GROUPS.index(group)
    return GROUPS[index - 1] if index > 0 else None


@dataclass(frozen=True)
class OldColumn:
    name: str
    not_null: bool
    default: str | None
    primary: bool
    integer_primary: bool


@dataclass(frozen=True)
class OldTable:
    name: str
    columns: tuple[OldColumn, ...]
    unique_sets: tuple[tuple[str, ...], ...]
    plain_indexes: tuple[tuple[str, tuple[str, ...]], ...]
    autoincrement: bool

    def primary(self) -> OldColumn:
        return next(column for column in self.columns if column.primary)

    def names(self) -> tuple[str, ...]:
        return tuple(column.name for column in self.columns)


def marker(old: str) -> str:
    return f"lg_{old}"


def kept(old: str, column: str) -> str:
    return f"lg_{old}__{column}"


def kept_rowid(old: str) -> str:
    return kept(old, "rowid")


def legacy_name(old: str) -> str:
    return f"legacy_{old}"


def kept_columns(old: OldTable) -> tuple[str, ...]:
    return (marker(old.name), *(kept(old.name, name) for name in old.names()), kept_rowid(old.name))


def kept_values(old: OldTable, alias: str, rowid: str) -> tuple[str, ...]:
    return ("1", *(f"{alias}.{name}" for name in old.names()), rowid)


def map_columns(m: TableMap, old: OldTable | None) -> tuple[str, ...]:
    extra = kept_columns(old) if m.role == MapRole.PRIMARY and old is not None else ()
    return (*m.owned(), *extra)


def map_values(
    m: TableMap, old: OldTable | None, rowid: str = "o.rowid", key: str | None = None
) -> tuple[str, ...]:
    expressions = tuple(key if key is not None and i == 0 else e for i, (_, e) in enumerate(m.columns))
    extra = kept_values(old, "o", rowid) if m.role == MapRole.PRIMARY and old is not None else ()
    return (*expressions, *extra)


def source_select(m: TableMap, old: OldTable | None, source: str) -> str:
    columns = map_columns(m, old)
    values = map_values(m, old)
    projection = ", ".join(f"{value} AS {column}" for value, column in zip(values, columns, strict=True))
    return f"SELECT {projection} FROM {source} AS o WHERE {m.where or 'true'} ORDER BY o.rowid"


def copied_filter(m: TableMap, table: NewTable) -> str:
    if m.role == MapRole.PRIMARY:
        return f"{marker(m.old)} = 1"
    return f"substr({table.key}, 1, {len(m.prefix) + 1}) = '{m.prefix}:'"


def copied_select(m: TableMap, old: OldTable | None, table: NewTable, name: str) -> str:
    return f"SELECT {', '.join(map_columns(m, old))} FROM {name} WHERE {copied_filter(m, table)}"


def copy_table_sql(name: str, table: NewTable, olds: tuple[OldTable, ...]) -> str:
    base = [f"{table.key} TEXT NOT NULL PRIMARY KEY", *(c for c in table.columns if c != table.key)]
    extra = [column for old in olds for column in kept_columns(old)]
    checks = [
        f"CHECK ({marker(old.name)} IS NULL OR {kept(old.name, column.name)} IS NOT NULL)"
        for old in olds
        for column in old.columns
        if column.not_null
    ]
    return f"CREATE TABLE {name} ({', '.join([*base, *extra, *checks])})"


def index_sql(table: str, old: OldTable) -> tuple[str, ...]:
    primary = f"CREATE UNIQUE INDEX {table}__{old.name}__pk ON {table} ({kept(old.name, old.primary().name)})"
    unique = tuple(
        f"CREATE UNIQUE INDEX {table}__{old.name}__u{n} ON {table} ({', '.join(kept(old.name, c) for c in cols)})"
        for n, cols in enumerate(old.unique_sets)
    )
    plain = tuple(
        f"CREATE INDEX {table}__{old.name}__{index} ON {table} ({', '.join(kept(old.name, c) for c in cols)})"
        for index, cols in old.plain_indexes
    )
    return (primary, *unique, *plain)


def copy_insert_sql(target: str, m: TableMap, old: OldTable | None, table: NewTable, source: str) -> str:
    columns = map_columns(m, old)
    insert = f"INSERT INTO {target} ({', '.join(columns)}) {source_select(m, old, source)}"
    if m.role != MapRole.PRIMARY:
        return insert
    updates = ", ".join(f"{c} = excluded.{c}" for c in columns if c != table.key)
    return f"{insert} ON CONFLICT({table.key}) DO UPDATE SET {updates} WHERE {target}.{marker(m.old)} IS NULL"


def view_sql(m: TableMap, old: OldTable) -> str:
    columns = [f"{kept(old.name, name)} AS {name}" for name in old.names()]
    exposed = [f"{kept_rowid(old.name)} AS rowid"] if m.expose_rowid else []
    projection = ", ".join([*columns, *exposed])
    return f"CREATE VIEW {old.name} AS SELECT {projection} FROM {m.new} WHERE {marker(old.name)} = 1"


def next_id(m: TableMap, old: OldTable) -> str:
    column = kept(old.name, old.primary().name)
    copied = f"COALESCE((SELECT max({column}) FROM {m.new}), 0)"
    if not old.autoincrement:
        return f"({copied} + 1)"
    sequence = f"COALESCE((SELECT seq FROM sqlite_sequence WHERE name = '{legacy_name(old.name)}'), 0)"
    return f"(max({copied}, {sequence}) + 1)"


def next_rowid(m: TableMap, old: OldTable) -> str:
    copied = f"COALESCE((SELECT max({kept_rowid(old.name)}) FROM {m.new}), 0)"
    kept_table = f"COALESCE((SELECT max(rowid) FROM {legacy_name(old.name)}), 0)"
    return f"(max({copied}, {kept_table}) + 1)"


def trigger_rowid(m: TableMap, old: OldTable) -> str:
    primary = old.primary()
    return f"o.{primary.name}" if primary.integer_primary else next_rowid(m, old)


def new_row_value(m: TableMap, old: OldTable, column: OldColumn) -> str:
    if column.integer_primary:
        return f"COALESCE(NEW.{column.name}, {next_id(m, old)})"
    if column.default is not None:
        return f"COALESCE(NEW.{column.name}, {column.default})"
    return f"NEW.{column.name}"


def row_source(values: tuple[str, ...], names: tuple[str, ...]) -> str:
    return "(SELECT " + ", ".join(f"{v} AS {n}" for v, n in zip(values, names, strict=True)) + ") AS o"


def trigger_name(old: str, action: str) -> str:
    return f"phase_c_{old}_{action}"


def is_merged(group: GroupSpec, m: TableMap) -> bool:
    return sum(1 for other in group.maps if other.new == m.new and other.role == MapRole.PRIMARY) > 1


def insert_trigger_sql(group: GroupSpec, m: TableMap, old: OldTable) -> str:
    table = group.table(m.new)
    columns = map_columns(m, old)
    values = map_values(m, old, rowid=trigger_rowid(m, old), key=m.trigger_key)
    source = row_source(tuple(new_row_value(m, old, c) for c in old.columns), old.names())
    insert = f"INSERT INTO {m.new} ({', '.join(columns)}) SELECT {', '.join(values)} FROM {source} WHERE true"
    if is_merged(group, m):
        updates = ", ".join(f"{c} = excluded.{c}" for c in columns if c != table.key)
        insert += f" ON CONFLICT({table.key}) DO UPDATE SET {updates} WHERE {m.new}.{marker(old.name)} IS NULL"
    return f"CREATE TRIGGER {trigger_name(old.name, 'insert')} INSTEAD OF INSERT ON {old.name} BEGIN {insert}; END"


def located(old: OldTable) -> str:
    primary = old.primary().name
    return f"{marker(old.name)} = 1 AND {kept(old.name, primary)} IS OLD.{primary}"


def update_trigger_sql(group: GroupSpec, m: TableMap, old: OldTable) -> str:
    table = group.table(m.new)
    primary = old.primary().name
    key_value = m.trigger_key or m.key_expression(table)
    pairs = [
        (column, value)
        for column, value in zip(map_columns(m, old), map_values(m, old), strict=True)
        if column not in (marker(old.name), kept_rowid(old.name))
    ]
    merged = is_merged(group, m)
    pairs = [
        (c, f"CASE WHEN o.{primary} IS OLD.{primary} THEN {m.new}.{c} ELSE {key_value} END" if c == table.key else v)
        for c, v in pairs
        if not (merged and c == table.key)
    ]
    source = row_source(tuple(f"NEW.{name}" for name in old.names()), old.names())
    targets = ", ".join(c for c, _ in pairs)
    values = ", ".join(v for _, v in pairs)
    body = f"UPDATE {m.new} SET ({targets}) = (SELECT {values} FROM {source}) WHERE {located(old)}"
    return f"CREATE TRIGGER {trigger_name(old.name, 'update')} INSTEAD OF UPDATE ON {old.name} BEGIN {body}; END"


def delete_trigger_sql(group: GroupSpec, m: TableMap, old: OldTable) -> str:
    if not is_merged(group, m):
        body = f"DELETE FROM {m.new} WHERE {located(old)};"
        return f"CREATE TRIGGER {trigger_name(old.name, 'delete')} INSTEAD OF DELETE ON {old.name} BEGIN {body} END"
    table = group.table(m.new)
    cleared = ", ".join(f"{c} = NULL" for c in map_columns(m, old) if c != table.key)
    markers = " AND ".join(
        f"{marker(other.old)} IS NULL" for other in group.maps if other.new == m.new and other.role == MapRole.PRIMARY
    )
    key = f"(SELECT {m.key_expression(table)} FROM {row_source(tuple(f'OLD.{n}' for n in old.names()), old.names())})"
    body = f"UPDATE {m.new} SET {cleared} WHERE {located(old)}; DELETE FROM {m.new} WHERE {table.key} = {key} AND {markers};"
    return f"CREATE TRIGGER {trigger_name(old.name, 'delete')} INSTEAD OF DELETE ON {old.name} BEGIN {body} END"


def derived_trigger_names(m: TableMap) -> tuple[str, str, str]:
    return tuple(f"phase_c_{m.new}_{m.old}_{action}" for action in ("insert", "update", "delete"))


def derived_triggers_sql(primary: TableMap, m: TableMap, old: OldTable, table: NewTable) -> tuple[str, ...]:
    names = old.names()
    flag = marker(old.name)
    new_source = row_source(tuple(f"NEW.{kept(old.name, n)}" for n in names), names)
    old_source = row_source(tuple(f"OLD.{kept(old.name, n)}" for n in names), names)
    insert_name, update_name, delete_name = derived_trigger_names(m)
    columns = ", ".join(m.owned())
    values = ", ".join(e for _, e in m.columns)
    old_key = f"(SELECT {m.key_expression(table)} FROM {old_source})"
    return (
        f"CREATE TRIGGER {insert_name} AFTER INSERT ON {primary.new} WHEN NEW.{flag} = 1 BEGIN "
        f"INSERT INTO {m.new} ({columns}) SELECT {values} FROM {new_source}; END",
        f"CREATE TRIGGER {update_name} AFTER UPDATE ON {primary.new} WHEN NEW.{flag} = 1 BEGIN "
        f"UPDATE {m.new} SET ({columns}) = (SELECT {values} FROM {new_source}) WHERE id = {old_key}; END",
        f"CREATE TRIGGER {delete_name} AFTER DELETE ON {primary.new} WHEN OLD.{flag} = 1 BEGIN "
        f"DELETE FROM {m.new} WHERE id = {old_key}; END",
    )


def compat_sql(group: GroupSpec, olds: dict[str, OldTable]) -> tuple[str, ...]:
    statements: list[str] = []
    for m in group.maps:
        if m.role != MapRole.PRIMARY:
            continue
        old = olds[m.old]
        statements += [view_sql(m, old), *(f(group, m, old) for f in (insert_trigger_sql, update_trigger_sql, delete_trigger_sql))]
    for m in group.maps:
        if m.role == MapRole.DERIVED:
            primary = next(p for p in group.maps if p.old == m.old and p.role == MapRole.PRIMARY)
            statements += derived_triggers_sql(primary, m, olds[m.old], group.table(m.new))
    return tuple(statements)


def compat_names(group: GroupSpec) -> tuple[str, ...]:
    names: list[str] = []
    for m in group.maps:
        if m.role == MapRole.PRIMARY and m.old not in names:
            names += [m.old, *(trigger_name(m.old, a) for a in ("insert", "update", "delete"))]
        if m.role == MapRole.DERIVED:
            names += derived_trigger_names(m)
    return tuple(names)


def all_compat_names() -> set[str]:
    return {name for group in GROUPS for name in compat_names(group)}
