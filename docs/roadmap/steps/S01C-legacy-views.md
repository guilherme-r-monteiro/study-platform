# S01C: Existing database as a subject, read through views (phase A)

Wave 2. Model class: strong model (it reads Portuguese legacy tables and must not change them). Size: M. Slice: 1.

## 1. Goal

Register the database of the existing installation (`desempenho/desempenho.sqlite`) as one Organon subject, and add read-only views with the new names over its tables ([migration.md, phase A](../../architecture/migration.md)).
After this step the new services can read the existing data with the new names. No existing table changes, no file moves, and the existing installation keeps working.
The existing subject keeps its current agenda: this step creates no unit recall state for it (learner decision of 2026-12-06, [decision 0004](../../decisions/0004-evolve-in-place-with-views.md)).

- System requirements delivered: `SYS_STUDY_LocalData` (the existing records stay in local files, read in place).
- Acceptance scenarios moved forward: none directly; it is the base of the migration constraint.

## 2. Depends on

| Step | What it gives |
|---|---|
| S01A | Store, migrations with backup and audit, `registry.json`, the operation registry |

## 3. Architecture slice

Component: `CMP_Store`. Read first: [migration.md §1, §2 phase A, §3](../../architecture/migration.md), [data-model.md](../../architecture/data-model.md), `pscpp/migracoes/*.sql` (the legacy schema), `pscpp/db.py` (`conectar`, `migrar`).

### 3.1 Registration

| Operation | Who | Writes | Input | Output |
|---|---|---|---|---|
| `register_legacy_subject` | A | yes | `{"db_path": str (absolute path of an existing file), "title": str, "language": str}` | `{"subject_id": "pscpp", "views": [view names], "already_registered": bool}` |

Rules:

1. The subject id is always `pscpp`. A second call with the same `db_path` returns `already_registered: true` and changes nothing.
2. The registry entry has `"kind": "legacy"` and `"db_path"`. The subject folder `subjects/pscpp/` holds only `backups/` and the `files/` folders; the database stays at `db_path`. `organon/store/db.py` opens `db_path` for an entry of kind `legacy`.
3. Before the first migration, the store copies the database with the online backup API into `subjects/pscpp/backups/` and runs `PRAGMA integrity_check` (S01A `backup.copy_and_check`).
4. The legacy subject runs only the migrations of the legacy track `organon/legacy/migrations/` and `0001_foundation.sql`. It does not run later subject migrations until the step that needs them says so.
5. Each write uses the busy timeout of S01A, because the existing server writes the same file.
6. `ORGANON_LEGACY_DB` (README §7.4) is a default for `db_path` in `organon api register_legacy_subject`.

### 3.2 Views (migration `organon/legacy/migrations/L001_phase_a_views.sql`)

Views only. Ids from more than one table are namespaced text ([migration.md §3](../../architecture/migration.md)). Names that phase B writes as new tables (`grade`, `item_flag`, `plan_day`, `unit_schedule`, `activity`, `time_target`, `prepared_session`, `unit_card`, `citation`, `narration`) get the prefix `pa_`, so that a later new table with the same name does not collide.

| View | Over | Columns and rules |
|---|---|---|
| `source` | `biblio_arquivo`, `gravacao` | `id` (`'ba:'` + `arquivo`, or `'gr:'` + `caminho`), `title` (`obra` or `nome`), `type` (`'slides'` or `'audio'`), `language` (`'pt'`), `origin_path` (`arquivo` or `caminho`), `origin_url` (null), `entered_at` (`importado_em` or `visto_em`), `sha256` (null), `parent_id` (null) |
| `unit` | `biblio_secao` | `id` (`'bs:'` + `id`), `source_id` (`'ba:'` + `arquivo`), `parent_id` (null), `ordinal` (`ordem`), `title` (`titulo`), `structure_origin` (`'heading'`), `words` (`chars / 6`, integer), `is_leaf` (1), `retired_at` (null) |
| `passage` | `biblio_paragrafo` | `id` (`'bp:'` + `id`), `unit_id` (`'bs:'` + `secao`), `ordinal` (`ordem`), `text` (`texto`), `ocr` (0) |
| `item` | `questao` | `id` (`'questao:'` + `id`), `path_id` (null), `unit_id` (null), `type_id` (`'choice'`), `type_major` (1), `body_json` (`json_object('prompt', texto)`), `answer_json` (`json_object('key', gabarito)`), `origin` (`'imported'` for `origem = 'SP'`, `'agent'` for `origem = 'IA'`), `status` (`'flagged'` when the id is in `questao_invalida`, else `'active'`) |
| `item_schedule` | `card_estado` | `item_id` (`'card:'` + `card`), `fsrs_json` (`fsrs`), `due` (`vence`), `stability` (`estabilidade`), `difficulty` (`dificuldade`), `reps` (`revisoes`), `lapses` (null), `last_review` (`ultima`) |
| `input` | `resposta` | `id` (`'resposta:'` + `id`), `session_id` (`'sessao:'` + `sessao` or null), `item_id` (`'questao:'` + `questao`), `kind` (`'answer'`), `context` (`'test'` when `origem = 'planilha'` or `sessao` is a `sessao` row with `tipo = 'simulado'`; else `'practice'`), `content_json` (`json_object('answer', resposta)`), `started_at` (`data`), `seconds` (`tempo_s`) |
| `session` | `sessao_estudo` | `id` (`'sessao_estudo:'` + `id`), `started_at` (`inicio`), `ended_at` (`fim`), `active_seconds` (`segundos`) |
| `pa_grade` | `resposta` | `id` (`'resposta:'` + `id`), `input_id` (same), `grader` (`'rule'`), `score` (`acerto`), `rating` (3 when `acerto >= 1`, 1 when `acerto <= 0`, else 2) |
| `pa_item_flag` | `questao_invalida`, `questao_feedback` | `id` (`'qi:'` + `questao` or `'qf:'` + `id`), `item_id` (`'questao:'` + `questao`), `reason` (`'invalid'` or `texto`), `flagged_at` (`desde` or `criado_em`), `handled_at` (null or `processado_em`), `action` (null or `acao`) |
| `pa_plan_day` | `agenda` | `computed_at` (`calculado_em`), `day` (`dia`), `ordinal` (`ordem`), `task_kind` (`'topic_cycle'`), `ref_id` (`'topico:'` + `topico`), `minutes` (null), `reason_json` (`json_object('giro', giro, 'intervalo', intervalo, 'prioridade', prioridade)`) |

The legacy `parametro` table gets no view in this step: the subject table `param` of `0001_foundation.sql` has the same name. S17B maps it with a fixed key map.

### 3.3 Read service

`organon/legacy/counts.py`: `view_counts(conn) -> dict[str, int]` and `table_counts(conn) -> dict[str, int]` for the pairs of §3.2. A count pair of each view equals the rows of its source tables (for `source`: `biblio_arquivo` plus `gravacao`; for `pa_item_flag`: `questao_invalida` plus `questao_feedback`).

| Operation | Who | Writes | Input | Output |
|---|---|---|---|---|
| `get_legacy_counts` | A | no | `{"subject_id": "pscpp"}` | `{"views": {name: n}, "tables": {name: n}}` |

### 3.4 Fixture database

`tools/fixtures/build_legacy_db.py <out.sqlite>` builds a database with the code of the existing installation (`pscpp.db.conectar` with the `PSCPP_DB` environment variable set to `<out>`, then `pscpp.db.migrar`), and inserts these rows:

| Table | Rows |
|---|---|
| `biblio_arquivo` | 2 |
| `biblio_secao` | 4 |
| `biblio_paragrafo` | 12 |
| `gravacao` | 1 |
| `questao` | 5 (3 with `origem = 'SP'`, 2 with `origem = 'IA'`) |
| `resposta` | 8 (5 with `origem = 'planilha'`, 3 with `origem = 'web'` and no session) |
| `questao_invalida` | 1 |
| `questao_feedback` | 1 |
| `card` | 2 |
| `card_estado` | 2 |
| `sessao_estudo` | 3 |
| `agenda` | 4 |
| `giro_evento` | 3 |

`tests/fixtures/legacy/expected-counts.json` holds the expected count of each view of §3.2: `source` 3, `unit` 4, `passage` 12, `item` 5, `item_schedule` 2, `input` 8, `session` 3, `pa_grade` 8, `pa_item_flag` 2, `pa_plan_day` 4.

### 3.5 Must not change

Any table, view, trigger or index of the legacy schema; `pscpp/`, `painel/`, `scripts/`, `testes/`, `plataforma.bat`, `desempenho/`; the files of S01A other than adding the `legacy` kind to `organon/store/db.py` and `organon/store/registry_file.py`; `tools/verify/`; `tests/fixtures/corpus/`.

No `unit_schedule` table and no `unit_schedule` row for the subject `pscpp` in this step.

## 4. Frameworks and libraries

No new package. Standard library `sqlite3`. Tests use pytest 9.2.0.

## 5. Files to create or change

```text
organon/legacy/__init__.py
organon/legacy/register.py            register_legacy_subject
organon/legacy/counts.py              view_counts, table_counts, get_legacy_counts
organon/legacy/migrations/L001_phase_a_views.sql
organon/store/db.py                   open a subject of kind legacy at db_path
organon/store/registry_file.py        entry fields kind and db_path
tools/fixtures/build_legacy_db.py
tests/fixtures/legacy/expected-counts.json
tests/unit/legacy/test_views.py
tests/integration/test_legacy_subject.py
```

## 6. Tests to write first

| Test | Proves |
|---|---|
| `test_views.py::test_view_counts_equal_table_counts` | On the fixture database, each view count equals `expected-counts.json` and the counts of its source tables |
| `test_views.py::test_ids_are_unique_per_view` | `SELECT count(*) = count(DISTINCT id)` for each view with an `id` |
| `test_views.py::test_input_context_mapping` | The 5 `planilha` answers are `test` and the 3 `web` answers without a session are `practice` |
| `test_views.py::test_flagged_item_status` | The item of `questao_invalida` has `status = 'flagged'` |
| `test_views.py::test_legacy_tables_unchanged` | The SHA-256 of the ordered rows of each legacy table is the same before and after the registration |
| `test_legacy_subject.py::test_register_twice_is_idempotent` | The second call returns `already_registered: true`; `organon_migration` has the same rows |
| `test_legacy_subject.py::test_backup_before_views` | `subjects/pscpp/backups/` has one file and its integrity check is `ok` |
| `test_legacy_subject.py::test_no_unit_schedule_for_legacy_subject` | After the registration, the table `unit_schedule` does not exist or has no row |
| `test_legacy_subject.py::test_existing_code_still_migrates` | `pscpp.db.migrar` runs again on the registered file with no error |

## 7. VALs

Setup: [protocol §3](../verification-protocol.md#3-setup-from-a-clean-clone) with `STEP=S01C`, then:

```bash
python tools/fixtures/build_legacy_db.py "$WORK/legacy.sqlite"
python - "$WORK/legacy.sqlite" > "$EVIDENCE/before.json" <<'PY'
import hashlib, json, sqlite3, sys
c = sqlite3.connect(sys.argv[1])
names = [r[0] for r in c.execute("select name from sqlite_master where type='table' and name not like 'sqlite_%' order by name")]
print(json.dumps({n: hashlib.sha256(repr(c.execute(f'select * from "{n}" order by 1').fetchall()).encode()).hexdigest() for n in names}))
PY
serve.sh start
```

```gherkin
Scenario: VAL_DEV_S01C_1 The existing database registers as one subject with a backup first
  # covers: SYS_STUDY_LocalData
  Given a fixture database built with the code of the existing installation
  When the agent registers it through the API
  Then the subject id is pscpp, a backup passes its integrity check, and a second call changes nothing
```

```bash
B="{\"db_path\": \"$WORK/legacy.sqlite\", \"title\": \"PSCPP\", \"language\": \"pt\"}"
run_val.sh VAL_DEV_S01C_1.1 -- "curl -sf -X POST -H 'content-type: application/json' -d '$B' http://127.0.0.1:$ORGANON_PORT/api/v1/register_legacy_subject | jq -e '.subject_id == \"pscpp\" and .already_registered == false and (.views | index(\"unit\") != null)'"
run_val.sh VAL_DEV_S01C_1.2 -- "curl -sf -X POST -H 'content-type: application/json' -d '$B' http://127.0.0.1:$ORGANON_PORT/api/v1/register_legacy_subject | jq -e '.already_registered == true'"
run_val.sh VAL_DEV_S01C_1.3 -- "f=\$(ls $ORGANON_HOME/subjects/pscpp/backups/*.sqlite | head -1) && python -c \"import sqlite3,sys; assert sqlite3.connect(sys.argv[1]).execute('pragma integrity_check').fetchone()[0] == 'ok'\" \"\$f\""
run_val.sh VAL_DEV_S01C_1.4 -- "jq -e '.subjects | map(select(.subject_id == \"pscpp\" and .kind == \"legacy\")) | length == 1' $ORGANON_HOME/registry.json"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S01C_2 View row counts equal the existing tables
  # covers: SYS_STUDY_LocalData
  Given the registered subject
  When the verifier reads the counts through the API
  Then each view count equals the expected count and the count of its source tables
```

```bash
run_val.sh VAL_DEV_S01C_2 -- "curl -sf -X POST -H 'content-type: application/json' -d '{\"subject_id\": \"pscpp\"}' http://127.0.0.1:$ORGANON_PORT/api/v1/get_legacy_counts > $EVIDENCE/counts.json && jq -e --slurpfile e tests/fixtures/legacy/expected-counts.json '.views == \$e[0]' $EVIDENCE/counts.json && python -c \"import sqlite3,json,sys; c=sqlite3.connect(sys.argv[1]); v=json.load(open(sys.argv[2]))['views']; q=lambda s: c.execute(s).fetchone()[0]; assert v['unit']==q('select count(*) from biblio_secao'); assert v['passage']==q('select count(*) from biblio_paragrafo'); assert v['input']==q('select count(*) from resposta'); assert v['source']==q('select count(*) from biblio_arquivo')+q('select count(*) from gravacao')\" $WORK/legacy.sqlite $EVIDENCE/counts.json"
```

Pass condition: exit 0.

```gherkin
Scenario: VAL_DEV_S01C_3 No existing table changed and the existing code still works
  # covers: SYS_STUDY_LocalData
  Given the hashes of each table before the registration
  When the verifier hashes them again and runs the migration of the existing code
  Then each hash is the same and the existing migration has no error
```

```bash
run_val.sh VAL_DEV_S01C_3.1 -- "python - $WORK/legacy.sqlite $EVIDENCE/before.json <<'PY'
import hashlib, json, sqlite3, sys
c = sqlite3.connect(sys.argv[1])
before = json.load(open(sys.argv[2]))
for n, h in before.items():
    now = hashlib.sha256(repr(c.execute(f'select * from \"{n}\" order by 1').fetchall()).encode()).hexdigest()
    assert now == h or n in ('organon_migration', 'migration_audit', 'job', 'param'), n
print('ok')
PY"
run_val.sh VAL_DEV_S01C_3.2 -- "PSCPP_DB=$WORK/legacy.sqlite python -c 'from pscpp import db; c = db.conectar(); db.migrar(c); print(\"ok\")'"
run_val.sh VAL_DEV_S01C_3.3 -- "python -m pytest -q testes"
```

Pass condition: each command exits 0. The four tables of `0001_foundation.sql` are new, so they are not in `before.json`; the exception list only keeps the check valid if a table name exists in both.

```gherkin
Scenario: VAL_DEV_S01C_4 The existing subject keeps its agenda: no unit recall state
  # covers: SYS_STUDY_LocalData
  Given the registered subject
  When the verifier reads the unit schedule of the subject
  Then the table does not exist or has no row, and the agenda rows are unchanged
```

```bash
run_val.sh VAL_DEV_S01C_4 -- "python - $WORK/legacy.sqlite <<'PY'
import sqlite3, sys
c = sqlite3.connect(sys.argv[1])
t = c.execute(\"select name from sqlite_master where name = 'unit_schedule'\").fetchall()
assert not t or c.execute('select count(*) from unit_schedule').fetchone()[0] == 0
assert c.execute('select count(*) from agenda').fetchone()[0] == 4
print('ok')
PY"
```

Pass condition: exit 0.

```gherkin
Scenario: VAL_DEV_S01C_5 The tests of the step pass
  # covers: SYS_STUDY_LocalData
  Given the clean clone
  When the verifier runs pytest
  Then no test fails
```

```bash
run_val.sh VAL_DEV_S01C_5 -- "python -m pytest -q tests testes"
```

Pass condition: exit 0.

After the last VAL: `serve.sh stop`.

## 8. Out of scope

- Registration of the real file of the learner. The learner runs `organon api register_legacy_subject` after the merge; the VALs use only the fixture database.
- Phase B writes and the unit recall of the existing subject: S09B adds the opt-in `start_unit_recall`, only on request of the learner.
- Services that read the views (outline, progress, plan): their own steps. They union `pa_<name>` with the new table `<name>` for the subject `pscpp`.
- Phase C (S17B).
