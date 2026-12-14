# S01A: Server foundation: package, start, store, operation registry, jobs

Wave 1. Model class: strong model (every later step builds on its contracts). Size: L. Slice: 1.

## 1. Goal

Create the `organon` package next to `pscpp/`, the `organon` command, the server on the loopback address, the subject store with migrations and backup, the operation registry with the HTTP routes, the OpenAPI description, the error shape, the command line, the job runner, the clock and the test operations.
After this step an agent can install Organon from a clone, start it with one command, create a subject and read the OpenAPI description.

- System requirements delivered: `SYS_STUDY_InstallFromRepo`, `SYS_STUDY_SingleCommandStart`, `SYS_STUDY_LocalData`, `SYS_STUDY_LoopbackServer`, `SYS_STUDY_ApiOperations` (the registry; each later step adds its operations), `SYS_STUDY_ApiDescription`, `SYS_STUDY_ApiValidation`.
- Acceptance scenarios moved forward: `VAL_STUDY_SetUpPathWithAgent` (the install step).

## 2. Depends on

| Step | What it gives |
|---|---|
| F0 | `tools/verify/` and the fixture corpus that the VALs use |

## 3. Architecture slice

Components: `CMP_Launcher`, `CMP_Store`, `CMP_Api`, `CMP_JobRunner` ([components-and-allocation.md](../../architecture/components-and-allocation.md)).
Read first: [agent-api.md §1](../../architecture/agent-api.md), [data-model.md §2.4 and §3](../../architecture/data-model.md), [deployment-and-access.md](../../architecture/deployment-and-access.md), [decision 0012](../../decisions/0012-http-api-from-one-operation-registry.md), [decision 0013](../../decisions/0013-one-database-per-subject.md), the [README §7 and §8](../README.md#7-shared-conventions).

### 3.1 Modules and their public interfaces

| Module | Public interface |
|---|---|
| `organon/settings.py` | `Settings` (Pydantic settings): `home: Path` from `ORGANON_HOME` (default `~/.organon`), `port: int` from `ORGANON_PORT` (default 8770), `host: Literal["127.0.0.1"]`, `test_mode: bool` from `ORGANON_TEST_MODE`, `job_threads: int`. `load_settings() -> Settings` |
| `organon/clock.py` | `now() -> datetime` (aware, local offset); `set_fixed(at: datetime) -> None`; `reset() -> None`. Only the test operations call `set_fixed` and `reset` |
| `organon/errors.py` | `OrganonError(code: str, message: str, field: str | None, status: int)`; subclasses `NotFound` (404), `Conflict` (409), `Invalid` (422). Each later step adds codes as `ErrorCode` members (`StrEnum`) |
| `organon/store/registry_file.py` | `RegistryFile(home)`: `subjects() -> list[SubjectEntry]`, `add_subject(entry) -> None`, `active() -> ActivePath | None`, `set_active(subject_id, path_id) -> None`. File `registry.json`, written atomically (temporary file and `os.replace`) |
| `organon/store/db.py` | `open_subject(home, subject_id) -> sqlite3.Connection`: WAL mode, `busy_timeout` 5000 ms, `foreign_keys` on, row factory `sqlite3.Row` |
| `organon/store/migrations.py` | `migrate(conn, subject_dir) -> list[str]`: applies each `organon/store/migrations/NNNN_name.sql` not in `organon_migration`, in number order, one transaction per file. Before the first pending file it calls `backup.copy_and_check`. It writes the row counts of each table that the file names, before and after, to `migration_audit` |
| `organon/store/backup.py` | `copy_and_check(conn, dest: Path) -> None`: SQLite online backup API into `backups/<UTC time>-before-<NNNN>.sqlite`, then `PRAGMA integrity_check` on the copy; raises `BackupFailed` when the result is not `ok` |
| `organon/store/subjects.py` | `create_subject(home, title, language) -> str` (id `s-` plus 8 lowercase hex characters); makes the folders of [deployment-and-access.md §2](../../architecture/deployment-and-access.md) and runs the migrations |
| `organon/api/registry.py` | `operation(name: str, *, who: set[Literal["agent", "web"]], writes: bool)` decorator for `def op(body: InputModel) -> OutputModel`; `OPERATIONS: dict[str, OperationSpec]`; `test_operation(name)` decorator for `_test/` operations |
| `organon/api/app.py` | `create_app(settings) -> FastAPI`: one `POST /api/v1/<name>` route per registered operation; `GET /api/v1/health`; `GET /api/v1/openapi.json` (OpenAPI 3.1, `operationId` = name); `_test/` routes only when `test_mode`; static web files at `/` from `organon/web/static/` (S01B fills them) |
| `organon/api/error_shape.py` | Handlers that turn `RequestValidationError` and `OrganonError` into `{"errors": [{"field", "code", "message"}]}`. Field paths use dots and `[n]`, for example `items[3].citations[0].quote`. The `body.` prefix of FastAPI is removed |
| `organon/jobs/runner.py` | `JobRunner(settings)`: `submit(subject_id, kind, args) -> str` (id `j-` plus 12 hex), `register(kind, handler)`, `start()`, `stop()`, `run_all_queued()`. Handlers get `(conn, args, report_progress)` and return a JSON value. A handler exception sets `state = failed` and `error_json = {"code", "message"}` |
| `organon/cli.py` | Typer app `organon`: `serve [--port]`, `setup` (no models yet; prints "nothing to download" until S04A), `api <name> --json <body>` (calls the operation in process, prints the output JSON, exit 1 and the `errors` JSON on error) |
| `organon/ops/subjects.py` | Operations below |
| `organon/ops/testing.py` | Test operations below |

### 3.2 Operations

| Operation | Who | Writes | Input | Output |
|---|---|---|---|---|
| `create_subject` | A | yes | `{"title": str (1 to 200), "language": str (BCP 47, 2 to 35 chars)}` | `{"subject_id": str}` |
| `list_subjects` | A, W | no | `{}` | `{"subjects": [{"subject_id", "title", "language", "paths": []}]}` (`paths` stays empty until S06A) |
| `get_job` | A, W | no | `{"job_id": str}` | `{"job_id", "kind", "state", "progress", "result", "error"}`; `unknown_job` 404 |

Test operations (only with `ORGANON_TEST_MODE=1`): `_test/clock` `{"now": "<ISO>"}` gives `{"now": "<ISO>"}`; `_test/clock_reset` `{}` gives `{"now": "<ISO>"}`; `_test/run_jobs` `{}` gives `{"ran": n}`.

### 3.3 Tables (migration `0001_foundation.sql`)

| Table | Columns |
|---|---|
| `organon_migration` | `name TEXT PRIMARY KEY`, `applied_at TEXT NOT NULL` |
| `migration_audit` | `id INTEGER PRIMARY KEY`, `migration TEXT`, `table_name TEXT`, `rows_before INTEGER`, `rows_after INTEGER`, `at TEXT` |
| `job` | as [data-model.md §2.4](../../architecture/data-model.md), with `CHECK (state IN ('queued','running','done','failed'))` and `subject_id`-free (one database per subject) |
| `param` | `key TEXT PRIMARY KEY`, `value_json TEXT NOT NULL`, `changed_at TEXT NOT NULL` |

### 3.4 Packaging

- `pyproject.toml` with the project name `organon`, license `Apache-2.0`, `requires-python = ">=3.12,<3.13"`, the script `organon = "organon.cli:app"`, the dependencies of [README §7.3](../README.md#73-pinned-versions) that this step needs, and the extras:
  - `dev`: `pytest==9.2.0`, `playwright==1.65.3`, `jsonschema==4.26.0`.
  - `docling` and `optimizer`: declared now, empty until S15A and S11B fill them ([decision 0024](../../decisions/0024-large-packages-on-demand.md)). The default install has no PyTorch.
- `README.md` at the root gets an "Install and start" part for Windows, macOS and Linux: `python -m venv .venv`, `pip install -e .`, `organon setup`, `organon serve`.
- `organon.bat` at the root runs `.venv\Scripts\organon.exe serve`.
- `.gitignore` excludes `.organon/`.
- `pytest.ini` gets `testpaths = testes tests`.

### 3.5 Must not change

`pscpp/`, `painel/`, `scripts/`, `testes/`, `plataforma.bat`, `plataforma.py`, `requirements.txt`, `tools/verify/`, `tests/fixtures/corpus/`.

## 4. Frameworks and libraries

fastapi 0.165.1, uvicorn 0.55.0, pydantic 2.14.4, httpx 0.29.0, typer 0.29.3, python-multipart 0.0.34; dev: pytest 9.2.0, playwright 1.65.3, jsonschema 4.26.0. Standard library `sqlite3` (SQLite 3.37 or later).

## 5. Files to create or change

```text
pyproject.toml  organon.bat  README.md (install part)  .gitignore  pytest.ini
organon/__init__.py  organon/settings.py  organon/clock.py  organon/errors.py  organon/cli.py
organon/api/__init__.py  organon/api/registry.py  organon/api/app.py  organon/api/error_shape.py
organon/store/__init__.py  organon/store/db.py  organon/store/migrations.py  organon/store/backup.py
organon/store/registry_file.py  organon/store/subjects.py  organon/store/migrations/0001_foundation.sql
organon/jobs/__init__.py  organon/jobs/runner.py
organon/ops/__init__.py  organon/ops/subjects.py  organon/ops/testing.py
organon/web/static/index.html     a placeholder page with the title "Organon"; S01B replaces it
tests/unit/store/test_migrations.py  tests/unit/store/test_backup.py  tests/unit/store/test_registry_file.py
tests/unit/api/test_registry.py  tests/unit/api/test_error_shape.py  tests/unit/jobs/test_runner.py
tests/unit/test_clock.py
tests/integration/test_foundation_api.py  tests/integration/test_cli.py
```

## 6. Tests to write first

| Test | Proves |
|---|---|
| `test_migrations.py::test_applies_pending_files_in_order_once` | Two runs apply each file once; `organon_migration` has one row per file |
| `test_migrations.py::test_writes_audit_rows` | `migration_audit` has a before and an after count per named table |
| `test_backup.py::test_backup_before_migration_passes_integrity_check` | A file appears in `backups/` before a pending migration, and its integrity check is `ok` |
| `test_backup.py::test_failed_check_stops_migration` | A stubbed check result `corrupt` raises `BackupFailed` and applies no file |
| `test_registry_file.py::test_atomic_write_keeps_old_file_on_crash` | A failure during the write leaves the old `registry.json` readable |
| `test_registry.py::test_each_operation_gets_one_route_and_operation_id` | A registered dummy operation appears as `POST /api/v1/dummy` with `operationId` `dummy` |
| `test_registry.py::test_test_operations_absent_without_test_mode` | `_test/clock` returns 404 and is not in the OpenAPI description when `test_mode` is false |
| `test_error_shape.py::test_each_field_error_is_listed` | A body with two bad fields gives status 422 and two entries with `field`, `code`, `message` |
| `test_error_shape.py::test_domain_error_uses_same_shape` | `NotFound(code="unknown_job")` gives 404 and one entry |
| `test_runner.py::test_job_states_and_result` | A handler that returns `{"n": 1}` gives `queued`, then `done` with the result |
| `test_runner.py::test_failed_handler_stores_typed_error` | An exception gives `failed` and `error.code` |
| `test_clock.py::test_fixed_clock_is_used` | After `set_fixed`, `now()` returns the fixed time |
| `test_foundation_api.py::test_create_and_list_subject_makes_folders` | The subject folder has `subject.sqlite`, `backups/`, `files/raw`, `files/figures`, `files/inputs`, `files/speech` |
| `test_cli.py::test_api_command_matches_http` | `organon api create_subject --json ...` prints the same keys as the HTTP call |

## 7. VALs

Setup: [protocol §3](../verification-protocol.md#3-setup-from-a-clean-clone) with `STEP=S01A`.

```gherkin
Scenario: VAL_DEV_S01A_1 Install from a clean clone with the documented commands
  # covers: SYS_STUDY_InstallFromRepo
  Given a clean clone and a new virtual environment
  When the verifier runs the install command of README.md
  Then the organon command exists and the default install has no PyTorch
```

```bash
run_val.sh VAL_DEV_S01A_1.1 -- "grep -q 'pip install -e .' README.md && grep -q 'organon serve' README.md"
run_val.sh VAL_DEV_S01A_1.2 -- "organon --help | grep -q serve"
run_val.sh VAL_DEV_S01A_1.3 -- "! python -c 'import torch'"
run_val.sh VAL_DEV_S01A_1.4 -- "grep -q 'Apache-2.0' pyproject.toml"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S01A_2 One command starts the server on the loopback address only
  # covers: SYS_STUDY_SingleCommandStart, SYS_STUDY_LoopbackServer
  Given the platform is installed
  When the verifier starts it with organon serve
  Then the health route answers on 127.0.0.1 and no socket listens on another address
```

```bash
run_val.sh VAL_DEV_S01A_2.1 -- "serve.sh start"
run_val.sh VAL_DEV_S01A_2.2 -- "curl -sf http://127.0.0.1:$ORGANON_PORT/api/v1/health | jq -e '.status == \"ok\"'"
run_val.sh VAL_DEV_S01A_2.3 -- "! ss -ltnH \"sport = :$ORGANON_PORT\" | awk '{print \$4}' | grep -vqx '127.0.0.1:$ORGANON_PORT'"
run_val.sh VAL_DEV_S01A_2.4 -- "ss -ltnH \"sport = :$ORGANON_PORT\" | grep -q '127.0.0.1:$ORGANON_PORT'"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S01A_3 The OpenAPI description lists each operation with schemas
  # covers: SYS_STUDY_ApiDescription, SYS_STUDY_ApiOperations
  Given the server runs
  When the verifier reads /api/v1/openapi.json
  Then it is OpenAPI 3.1 and each operation has an operationId, a request body schema and a 200 response schema
```

```bash
run_val.sh VAL_DEV_S01A_3.1 -- "curl -sf http://127.0.0.1:$ORGANON_PORT/api/v1/openapi.json > $EVIDENCE/openapi.json && jq -e '.openapi | startswith(\"3.1\")' $EVIDENCE/openapi.json"
run_val.sh VAL_DEV_S01A_3.2 -- "jq -e '[.paths[\"/api/v1/create_subject\", \"/api/v1/list_subjects\", \"/api/v1/get_job\"].post.operationId] == [\"create_subject\",\"list_subjects\",\"get_job\"]' $EVIDENCE/openapi.json"
run_val.sh VAL_DEV_S01A_3.3 -- "jq -e '[.paths | to_entries[] | select(.key | startswith(\"/api/v1/\") and (. != \"/api/v1/health\") and (. != \"/api/v1/openapi.json\") and (. != \"/api/v1/upload_recall_audio\") and (. != \"/api/v1/upload_input_file\")) | .value.post | (.requestBody.content[\"application/json\"].schema != null) and (.responses[\"200\"].content[\"application/json\"].schema != null)] | all' $EVIDENCE/openapi.json"
run_val.sh VAL_DEV_S01A_3.4 -- "jq -e '[.paths | keys[] | select(startswith(\"/api/v1/_test\"))] | length == 0' $EVIDENCE/openapi.json"
```

Pass condition: each command exits 0. In the regression set of later steps, command 2 stays the same and command 3 checks every operation that exists then, except the two multipart upload operations `upload_recall_audio` (S09C) and `upload_input_file` (S13C). Command 4 passes because the OpenAPI description never lists the test operations, also in test mode.

```gherkin
Scenario: VAL_DEV_S01A_4 A bad request gets each field error
  # covers: SYS_STUDY_ApiValidation
  Given the server runs
  When the verifier sends create_subject with a missing title and a language of 1 character
  Then the status is 422 and the body lists both fields with a code and a message
```

```bash
run_val.sh VAL_DEV_S01A_4 -- "curl -s -o $EVIDENCE/bad.json -w '%{http_code}' -X POST -H 'content-type: application/json' -d '{\"language\": \"e\"}' http://127.0.0.1:$ORGANON_PORT/api/v1/create_subject | grep -qx 422 && jq -e '(.errors | map(.field) | sort) == [\"language\",\"title\"] and (.errors | all(.code != null and .message != null))' $EVIDENCE/bad.json"
```

Pass condition: exit 0.

```gherkin
Scenario: VAL_DEV_S01A_5 A subject keeps its data in local files under ORGANON_HOME
  # covers: SYS_STUDY_LocalData
  Given the server runs with ORGANON_HOME in the work folder
  When the verifier creates a subject
  Then the registry and the subject database are files under ORGANON_HOME, and a backup exists after the first migration
```

```bash
printf '%s' '{"steps": [{"op": "create_subject", "body": {"title": "Spanish", "language": "es"}, "save": {"subject": ".subject_id"}}, {"op": "list_subjects", "body": {}, "expect": ".subjects | map(.title) | index(\"Spanish\") != null"}]}' > "$WORK/seed_subject.json"
run_val.sh VAL_DEV_S01A_5.1 -- "apiseq.py $WORK/seed_subject.json --vars $EVIDENCE/vars.json"
run_val.sh VAL_DEV_S01A_5.2 -- "S=\$(jq -r .subject $EVIDENCE/vars.json); test -f $ORGANON_HOME/registry.json && test -f $ORGANON_HOME/subjects/\$S/subject.sqlite && for d in raw figures inputs speech; do test -d $ORGANON_HOME/subjects/\$S/files/\$d || exit 1; done"
run_val.sh VAL_DEV_S01A_5.3 -- "S=\$(jq -r .subject $EVIDENCE/vars.json); python -c \"import sqlite3,sys; c=sqlite3.connect('$ORGANON_HOME/subjects/'+sys.argv[1]+'/subject.sqlite'); assert c.execute('select count(*) from organon_migration').fetchone()[0] >= 1; assert c.execute('pragma journal_mode').fetchone()[0] == 'wal'\" \$S"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S01A_6 Test operations exist only in test mode
  # covers: SYS_STUDY_ApiOperations
  Given the server runs with ORGANON_TEST_MODE=1
  When the verifier sets the clock
  Then the server returns the set time
  And a server without test mode returns 404 for the same route
```

```bash
run_val.sh VAL_DEV_S01A_6.1 -- "curl -sf -X POST -H 'content-type: application/json' -d '{\"now\": \"2026-12-07T08:00:00-03:00\"}' http://127.0.0.1:$ORGANON_PORT/api/v1/_test/clock | jq -e '.now | startswith(\"2026-12-07T08:00:00\")'"
run_val.sh VAL_DEV_S01A_6.2 -- "serve.sh stop && ORGANON_TEST_MODE= ORGANON_PORT=8798 SERVE_CMD='organon serve --port 8798' HEALTH_URL=http://127.0.0.1:8798/api/v1/health serve.sh start && test \$(curl -s -o /dev/null -w '%{http_code}' -X POST -H 'content-type: application/json' -d '{}' http://127.0.0.1:8798/api/v1/_test/clock_reset) = 404; R=\$?; serve.sh stop; exit \$R"
run_val.sh VAL_DEV_S01A_6.3 -- "serve.sh start"
```

Pass condition: each command exits 0. Command 3 restarts the test-mode server for the next VALs.

```gherkin
Scenario: VAL_DEV_S01A_7 The command line runs the same operations
  # covers: SYS_STUDY_ApiOperations
  Given the platform is installed
  When the verifier calls list_subjects through the organon command
  Then the output is the same JSON shape as the HTTP call
```

```bash
run_val.sh VAL_DEV_S01A_7 -- "organon api list_subjects --json '{}' | jq -e '.subjects | type == \"array\"'"
```

Pass condition: exit 0.

```gherkin
Scenario: VAL_DEV_S01A_8 The unit and integration tests pass
  # covers: SYS_STUDY_LocalData, SYS_STUDY_ApiValidation
  Given the clean clone
  When the verifier runs pytest on the new and the old tests
  Then no test fails
```

```bash
run_val.sh VAL_DEV_S01A_8 -- "python -m pytest -q tests testes"
```

Pass condition: exit 0. The old tests in `testes/` must still pass: this proves that the existing installation keeps working.

After the last VAL: `serve.sh stop`.

## 8. Out of scope

- The web interface (S01B), the existing database (S01C), the trace test (S01D).
- Every operation other than the three above; each later step adds its own.
- Model downloads in `organon setup` (S04A, S05A, S08B add them).
- The private-network write guard (S08A).
