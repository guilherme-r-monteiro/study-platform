# S17B: Phase C: copy the existing tables, with compatibility views

Wave 14. Model class: strong model (data migration of the database in daily use). Size: L. Slice: 17.

## 1. Goal

Build the phase C copy of [migration.md §2](../../architecture/migration.md#phase-c-copy-one-group-at-a-time): for each group of existing tables, copy the rows into the new tables, keep the old tables as `legacy_<name>`, and put compatibility views with the old names over the new tables, so that `pscpp/` keeps working.
The copy runs one group at a time, on a command of the learner. This step builds and proves the tool on a fixture database. It never runs the copy on the database of the learner.

- System requirements delivered: none. This is the migration constraint.
- Acceptance scenarios moved forward: `VAL_STUDY_PhoneSession` and `VAL_STUDY_SpacedReview` on the copied data.

The existing subject keeps its current agenda after each copy (learner decision 4, [decision 0004](../../decisions/0004-evolve-in-place-with-views.md)): the copy does not create unit recall states.

## 2. Depends on

| Step | What it gives |
|---|---|
| S17A | `organon start-all`, the legacy proxy, the fixture builder `tests/fixtures/legacy/build_legacy_db.py` (from S01C), the smoke VALs on the existing subject |
| S01C, through S17A | The phase A read views over the existing tables, the subject `pscpp` and its path `pscpp-main` |
| S01A, through S17A | `organon/store/backup.py::copy_and_check`, `migration_audit` |

## 3. Architecture slice

Components: `CMP_Store` and the services that read each group. Read first: [migration.md](../../architecture/migration.md) (all), [data-model.md](../../architecture/data-model.md), [decision 0004](../../decisions/0004-evolve-in-place-with-views.md), `pscpp/db.py`, `pscpp/migracoes/*.sql`, `pscpp/vistas/atividade.sql`.

### 3.1 Groups

In this order (lowest risk first). Each group is one release; the tool refuses a group when the group before it is not copied.

| # | Group | Existing tables | New tables | Id rule |
|---|---|---|---|---|
| 1 | `flags` | `questao_invalida`, `questao_feedback` | `item_flag` | `questao_invalida:<questao>`, `questao_feedback:<id>` |
| 2 | `sessions` | `sessao`, `sessao_estudo`, `leitura` | `session`, `activity` | `sessao:<id>`, `sessao_estudo:<id>`, `leitura:<id>` |
| 3 | `schedules_inputs` | `card_estado`, `card`, `resposta`, `card_revisao` | `item_schedule`, `input`, `grade` | `card:<id>`, `resposta:<id>`, `card_revisao:<id>` |
| 4 | `items` | `questao`, `card` of kind audio | `item` | `questao:<id>`, `card:<id>` |
| 5 | `units_passages` | `biblio_secao`, `biblio_paragrafo`, `janela` | `unit`, `passage` | `biblio_secao:<id>`, `biblio_paragrafo:<id>`, `janela:<id>` |
| 6 | `recordings` | `gravacao` | `source` | `gravacao:<sha of caminho>` |

The table `card` feeds two groups. Group 3 renames it to `legacy_card`; group 4 then reads its audio cards from `legacy_card`. The same rule holds for any existing table that a later group reads after an earlier group renamed it.

`organon/legacy/groups.py` holds one `GroupSpec` per group: the existing tables, the new tables, the column map (an SQL `SELECT` per new table over the existing table), the compatibility view SQL per old name (an inverse `SELECT` over the new table), and the `INSTEAD OF` triggers for each write that `pscpp/` does on the group (found with `grep -n "INSERT INTO <table>\|UPDATE <table>\|DELETE FROM <table>" pscpp/ scripts/`).

### 3.2 Copy procedure (one group)

`organon/legacy/phase_c.py::copy_group(db_path: Path, group: str) -> CopyReport`:

1. Refuse when the group is already copied (a row in `organon_migration` named `phase_c_<group>`) or when the previous group is not.
2. Backup: `copy_and_check` into `backups/`; a failed integrity check stops the copy.
3. Create the new tables under temporary names `copy_<name>`; insert the rows through the column map.
4. Check: per table, the row count of the source equals the row count of the copy; the checksum of the source equals the checksum of the copy; each id is unique; each id that points to another group resolves through that group's table or read view. The checksum is the SHA-256 of the canonical JSON (sorted keys, UTF-8) of the mapped rows sorted by id, computed with the same column map from the source and from the copy. A failed check drops the `copy_` tables and stops.
5. One transaction (`BEGIN IMMEDIATE`):
   - drop the phase A read views of the group and each existing view or trigger whose SQL reads a table of the group (found in `sqlite_master` by name match), and keep their SQL;
   - `ALTER TABLE <old> RENAME TO legacy_<old>` for each existing table;
   - rename `copy_<name>` to `<name>` (or insert into the existing new table, when phase B already created it: then the rows of phase B stay and the copied rows are added; ids cannot collide because copied ids are namespaced);
   - create the compatibility views with the old names and their `INSTEAD OF` triggers;
   - create again the dropped views and triggers from their kept SQL;
   - insert `phase_c_<group>` into `organon_migration` and the counts into `migration_audit`.
6. Run `PRAGMA integrity_check` and `PRAGMA foreign_key_check`; a failure rolls back to the backup file and reports it.

`organon/legacy/phase_c.py::undo_group(db_path, group)`: allowed while `legacy_<old>` exists and the group is the last copied one; in one transaction it drops the compatibility views and triggers, renames `legacy_<old>` back, moves the rows that were written after the copy back through the inverse map, and removes the `phase_c_<group>` row.

`organon/legacy/phase_c.py::write_check(db_path, group) -> WriteCheckReport`: inside a transaction that it rolls back at the end, for each compatibility view with a trigger it inserts one marked row through the view, then reads it through the new table and through each dependent existing view (from `sqlite_master`), and reports `{"view", "trigger_ok", "new_table_has_row", "dependent_views": [{"name", "sees_row"}]}`.

### 3.3 Command line

| Command | Output |
|---|---|
| `organon legacy plan --db <path>` | JSON: the groups, their state (`copied` or `pending`), the row counts |
| `organon legacy copy --db <path> --group <g>` | JSON `CopyReport`: `{"group", "backup", "tables": [{"name", "source_rows", "copy_rows", "source_checksum", "copy_checksum", "ids_unique"}], "dropped_and_recreated": [names], "ok": bool}`; exit 1 when `ok` is false |
| `organon legacy verify --db <path> --group <g>` | Same table checks on a copied group, from `legacy_<old>` against the new tables |
| `organon legacy write-check --db <path> --group <g>` | JSON `WriteCheckReport`; exit 1 when any value is false |
| `organon legacy undo --db <path> --group <g>` | JSON `{"group", "ok"}` |

`--db` is required. The command refuses the path of the real database of the learner when it runs under a test (`ORGANON_TEST_MODE=1`), and it never has a default path.

### 3.4 Must not change

`pscpp/` (its code must keep working unchanged on the compatibility views), `testes/`, `plataforma.bat`, the files in `pscpp/migracoes/`, `tools/verify/`, `tests/fixtures/corpus/`. No `unit_schedule` row is created by the copy.

## 4. Frameworks and libraries

No new package. Standard library `sqlite3`, `hashlib`, `json`.

## 5. Files to create or change

```text
organon/legacy/groups.py
organon/legacy/phase_c.py
organon/legacy/checksum.py
organon/cli.py                         legacy plan | copy | verify | write-check | undo
organon/store/migrations/1710_phase_b_tables.sql   only if a new table of a group does not exist yet
tests/fixtures/legacy/build_legacy_db.py           extend: rows in every table of the six groups (deterministic counts)
tests/unit/legacy/test_checksum.py
tests/integration/test_phase_c_groups.py
tests/integration/test_phase_c_legacy_routes.py
```

## 6. Tests to write first

| Test | Proves |
|---|---|
| `test_checksum.py::test_same_rows_same_checksum` | Order of insert does not change the checksum |
| `test_checksum.py::test_one_changed_value_changes_checksum` | A changed cell gives another checksum |
| `test_phase_c_groups.py::test_copy_each_group_in_order` | Groups 1 to 6 copy with equal counts and checksums |
| `test_phase_c_groups.py::test_group_out_of_order_refused` | `items` before `schedules_inputs` is refused |
| `test_phase_c_groups.py::test_failed_backup_check_stops` | A stubbed integrity result stops before any rename |
| `test_phase_c_groups.py::test_dependent_view_sees_new_rows` | After `sessions`, a row inserted through the compatibility view `sessao_estudo` shows in the view `atividade` |
| `test_phase_c_groups.py::test_undo_restores_legacy_tables` | After `undo`, the old tables have their names and the rows written after the copy |
| `test_phase_c_groups.py::test_no_unit_schedule_rows` | After all groups, `unit_schedule` has no row for the subject |
| `test_phase_c_legacy_routes.py::test_routes_equal_before_and_after` | The JSON of the existing routes is equal before and after each group (§7, VAL 3) |

## 7. VALs

Setup: [protocol §3](../verification-protocol.md#3-setup-from-a-clean-clone) with `STEP=S17B` and `organon setup`. Build two equal fixture databases; the second one is the reference that is never copied:

```bash
python tests/fixtures/legacy/build_legacy_db.py "$WORK/legacy.sqlite"
cp "$WORK/legacy.sqlite" "$WORK/reference.sqlite"
export GROUPS="flags sessions schedules_inputs items units_passages recordings"
```

```gherkin
Scenario: VAL_DEV_S17B_1 Each group copies with equal counts, equal checksums and unique ids, after a checked backup
  # covers: none (migration constraint)
  Given the fixture database built by the existing migrations and testes/apoio.py
  When the verifier copies the six groups in order
  Then each report is ok, each table has equal counts and checksums and unique ids, and one backup per group passed its integrity check
```

```bash
for g in $GROUPS; do
  run_val.sh VAL_DEV_S17B_1.$g -- "organon legacy copy --db $WORK/legacy.sqlite --group $g > $EVIDENCE/copy-$g.json; jq -e '.ok and (.tables | length > 0) and (.tables | all(.source_rows == .copy_rows and .source_checksum == .copy_checksum and .ids_unique and .source_rows > 0))' $EVIDENCE/copy-$g.json"
done
run_val.sh VAL_DEV_S17B_1.backups -- "test \$(ls $WORK/backups/*.sqlite 2>/dev/null | wc -l) -ge 6 && for f in $WORK/backups/*.sqlite; do python -c \"import sqlite3,sys; assert sqlite3.connect(sys.argv[1]).execute('pragma integrity_check').fetchone()[0]=='ok'\" \$f || exit 1; done"
```

Pass condition: each command exits 0. The fixture builder puts at least one row in each existing table of each group, so `source_rows > 0` holds. The backups of a database file outside a subject folder go to `backups/` next to the file.

```gherkin
Scenario: VAL_DEV_S17B_2 A row written through a compatibility view is read back through the new table and each dependent existing view
  # covers: none (migration constraint)
  Given the six copied groups
  When the verifier runs the write check of each group
  Then each trigger works, the new table has the row, and each dependent view sees it
```

```bash
for g in $GROUPS; do
  run_val.sh VAL_DEV_S17B_2.$g -- "organon legacy write-check --db $WORK/legacy.sqlite --group $g > $EVIDENCE/wc-$g.json; jq -e '.checks | all(.trigger_ok and .new_table_has_row and (.dependent_views | all(.sees_row)))' $EVIDENCE/wc-$g.json"
done
```

Pass condition: each command exits 0. For the group `sessions`, the report must list the view `atividade` as a dependent view: `jq -e '[.checks[].dependent_views[].name] | index("atividade") != null' $EVIDENCE/wc-sessions.json` is part of the pass condition, run as:

```bash
run_val.sh VAL_DEV_S17B_2.atividade -- "jq -e '[.checks[].dependent_views[].name] | index(\"atividade\") != null' $EVIDENCE/wc-sessions.json"
```

```gherkin
Scenario: VAL_DEV_S17B_3 The routes of the existing installation give the same answers on the copied data
  # covers: none (migration constraint)
  Given the reference database and the copied database
  When the existing app answers the same routes on each, on the same fixed date
  Then each JSON answer is equal
```

```bash
run_val.sh VAL_DEV_S17B_3 -- python - <<'PY'
import importlib, json, os, sys
from unittest import mock
import datetime as dt
ROUTES = ["/api/hoje", "/api/planejamento", "/api/desempenho", "/api/acervo", "/api/simulados", "/api/info"]
def answers(db):
    os.environ["PSCPP_DB"] = db
    for m in [m for m in list(sys.modules) if m.startswith("pscpp")]:
        del sys.modules[m]
    from fastapi.testclient import TestClient
    import pscpp.web.app as app_mod
    c = TestClient(app_mod.app)
    out = {}
    for r in ROUTES:
        resp = c.get(r)
        out[r] = (resp.status_code, resp.json() if resp.status_code == 200 else None)
    return out
w = os.environ["WORK"]
a = answers(f"{w}/reference.sqlite")
b = answers(f"{w}/legacy.sqlite")
diff = [r for r in ROUTES if a[r] != b[r]]
assert not diff, diff
assert all(a[r][0] == 200 for r in ROUTES), {r: a[r][0] for r in ROUTES}
print("ok")
PY
```

Pass condition: exit 0 and the last line of `out.txt` is `ok`. Both calls run in the same minute of the same day, so date-dependent answers are equal.

```gherkin
Scenario: VAL_DEV_S17B_4 The old code connects and reads every old name with the same rows
  # covers: none (migration constraint)
  Given the copied database and the reference database
  When the existing code opens each one with pscpp.db.conectar and reads each old table name of the six groups
  Then the connection applies no new migration and each old name gives the same rows as the reference
```

```bash
run_val.sh VAL_DEV_S17B_4 -- python - <<'PY'
import os, sqlite3
from pscpp import db
w = os.environ["WORK"]
OLD = ["questao_invalida", "questao_feedback", "sessao", "sessao_estudo", "leitura", "card_estado", "card", "resposta", "card_revisao", "questao", "biblio_secao", "biblio_paragrafo", "janela", "gravacao"]
def rows(path):
    c = db.conectar(path)
    return {t: sorted(map(tuple, c.execute(f"SELECT * FROM {t}").fetchall()), key=repr) for t in OLD}
before = sqlite3.connect(f"{w}/legacy.sqlite").execute("SELECT count(*) FROM migracao").fetchone()[0]
a, b = rows(f"{w}/reference.sqlite"), rows(f"{w}/legacy.sqlite")
after = sqlite3.connect(f"{w}/legacy.sqlite").execute("SELECT count(*) FROM migracao").fetchone()[0]
assert before == after, (before, after)
diff = [t for t in OLD if a[t] != b[t]]
assert not diff, diff
print("ok")
PY
```

Pass condition: exit 0 and the last line of `out.txt` is `ok`. This VAL runs before VAL 6 (undo), so `gravacao` is a compatibility view here. The compatibility views give the same columns, in the same order, as the old tables.

```gherkin
Scenario: VAL_DEV_S17B_5 VAL_STUDY_PhoneSession and VAL_STUDY_SpacedReview on the copied data
  # covers: none (migration constraint); runs VAL_STUDY_PhoneSession and VAL_STUDY_SpacedReview
  Given Organon and the existing server started on the copied database
  When the verifier runs the phone session and spaced review VALs of S17A
  Then they pass, and the existing subject has no unit recall state
```

```bash
export ORGANON_LEGACY_DB=$WORK/legacy.sqlite PSCPP_DB=$WORK/legacy.sqlite
export SERVE_CMD="organon start-all --port $ORGANON_PORT --legacy-port 8797 --no-browser"
serve.sh start
```

Then run the commands of `VAL_DEV_S17A_4` and `VAL_DEV_S17A_5` from [S17A §7](S17A-switch.md#7-vals) with the ids `VAL_DEV_S17B_5.phone.<n>` and `VAL_DEV_S17B_5.spaced`, and:

```bash
run_val.sh VAL_DEV_S17B_5.no_unit_recall -- "python -c \"import sqlite3,sys; c=sqlite3.connect(sys.argv[1]); t=[r[0] for r in c.execute(\\\"select name from sqlite_master where name='unit_schedule'\\\")]; assert not t or c.execute('select count(*) from unit_schedule').fetchone()[0]==0\" $WORK/legacy.sqlite"
serve.sh stop
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S17B_6 Undo of the last group restores the old tables
  # covers: none (migration constraint)
  Given the six copied groups
  When the verifier undoes the group recordings
  Then the table gravacao is a table again, legacy_gravacao is gone, and the row counts equal the reference
```

```bash
run_val.sh VAL_DEV_S17B_6.1 -- "organon legacy undo --db $WORK/legacy.sqlite --group recordings | jq -e '.ok'"
run_val.sh VAL_DEV_S17B_6.2 -- "python -c \"import sqlite3,sys; c=sqlite3.connect(sys.argv[1]); r=sqlite3.connect(sys.argv[2]); t=dict(c.execute(\\\"select name,type from sqlite_master where name in ('gravacao','legacy_gravacao')\\\").fetchall()); assert t=={'gravacao':'table'}, t; q='select count(*) from gravacao'; assert c.execute(q).fetchone()==r.execute(q).fetchone()\" $WORK/legacy.sqlite $WORK/reference.sqlite"
```

Pass condition: both commands exit 0.

```gherkin
Scenario: VAL_DEV_S17B_7 The copy never touches the real database and the tests pass
  # covers: none (migration constraint)
  Given the clean clone
  When the verifier asks for a copy without --db, and runs pytest
  Then the command refuses with a non-zero exit code, and no test fails
```

```bash
run_val.sh VAL_DEV_S17B_7.1 -- "! organon legacy copy --group flags"
run_val.sh VAL_DEV_S17B_7.2 -- "python -m pytest -q tests testes"
```

Pass condition: both commands exit 0.

## 8. Out of scope

- The copy on the database of the learner: the learner runs `organon legacy copy --db desempenho/desempenho.sqlite --group <g>`, one group per release, after the switch.
- The removal of `legacy_<name>` tables: only after the learner agrees, or never.
- The port of the routes of each group to the new services, and the removal of the triggers when no existing code writes to a group.
- The move of the existing subject to the FSRS unit recall (S09B, on request of the learner).

## Step file correction

1. `tests/fixtures/legacy/build_legacy_db.py` did not exist on main. The S01C builder is `tools/fixtures/build_legacy_db.py`. The new file runs that builder, then adds rows to `sessao`, `leitura`, `card_revisao`, `janela` and `questao_secao`. The counts of `tests/fixtures/legacy/expected-counts.json` do not change.
2. VAL 3: `pscpp.web.app` has no `app` object. Make the client with `criar_app(db, transcrever=False, caminho_indice=f"{w}/indice.sqlite")` in place of `app_mod.app`.
3. `test_dependent_view_sees_new_rows`: the view `atividade` does not read `sessao_estudo`. The test writes through the compatibility view `leitura`, which `atividade` reads.
4. Through a view, `rowid` gives the error `no such column: rowid`. `gravacao` has a text key, and `gravacao_unica`, `atividade` and the audio routes read `gravacao.rowid`. So the compatibility view `gravacao` has one more column, `rowid`, at the end. VAL 4 compares `SELECT *`, so it finds this column on `gravacao`. Compare the first 11 columns of `gravacao`.
5. SQLite has no SHA-256 function for the connections of `pscpp/`. Rows that `pscpp/` adds to `gravacao` after the copy get the id `gravacao:path:<hex of caminho>`.
