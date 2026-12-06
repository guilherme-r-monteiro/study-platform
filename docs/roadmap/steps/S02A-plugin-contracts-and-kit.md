# S02A: Plugin contracts v1, templates and the kit commands

Wave 2. Model class: strong model (the contracts are the base of every plugin). Size: L. Slice: 2.

## 1. Goal

Write the six plugin contracts at major version 1, the JSON Schemas of the manifest, the messages and the grade result, one working template per plugin kind, and the offline test tool behind `organon plugin new`, `organon plugin check` and `organon plugin pack`.
After this step an agent can copy a template, change it, and get a JSON report that names each check that passes or fails, with no network and no running server.

- System requirements delivered: `SYS_STUDY_PluginKit` (the template, the contract documents and the offline test tool for each kind; the frame and runner check groups come in S02C, the grade recipes in S02B).
- Acceptance scenarios moved forward: `VAL_STUDY_PracticeWithFeedback` (contract part).

## 2. Depends on

| Step | What it gives |
|---|---|
| S01A | The `organon` package, the Typer command, `pyproject.toml`, the test layout |

## 3. Architecture slice

Components: `CMP_PluginKit` ([components-and-allocation.md](../../architecture/components-and-allocation.md)).
Read first: [plugin-architecture.md](../../architecture/plugin-architecture.md) §2 to §7, [decision 0015](../../decisions/0015-plugin-contracts-and-kit.md), [decision 0016](../../decisions/0016-plugin-isolation.md), the [README §8.1 interface ledger](../README.md#81-interface-ledger).

### 3.1 The kit folder

```text
plugin-kit/
  README.md                       workflow, the four rules of plugin-architecture §7.3, the commands
  contracts/
    item-type.md  tool.md  code-runner.md  renderer.md  ingestor.md  audio-grader.md
    manifest.schema.json          JSON Schema 2020-12 of plugin.json (plugin-architecture §3.1)
    messages.schema.json          the frame messages of plugin-architecture §3.2 and the run and result messages of §8.2
    grade-result.schema.json      {"score": 0..1, "feedback": str, "steps"?: [...], "criteria"?: [...]}
    ingestor-output.schema.json   one JSON line of the ingestor output (ledger)
    worker-messages.schema.json   request and reply of the worker protocol (ledger)
    spdx-ids.json                 {"licenseListVersion": "<version>", "ids": [...]} from the SPDX license list data
  lib/
    organon_worker.py             the JSON-lines loop for a worker: register(method, fn); run()
  templates/
    item-type/  tool/  code-runner/  renderer/  ingestor/  audio-grader/
  harness/                        empty in this step; S02C adds frame-host.html
  examples/                       empty in this step; S13A and S14D add examples
```

Each contract document has the sections: Purpose, Manifest fields of the kind (`kind_fields`), Schemas, Messages, Rules, Fixtures, Checks (with the check ids of §3.4), and one complete example.

### 3.2 Templates

Each template is a complete plugin that passes every check group that exists when it runs. A check group that a later step adds reports `skipped` until that step merges.

| Kind | Template id | Content |
|---|---|---|
| Item type | `template-item` | Body `{"prompt": str}`, answer `{"value": str}`, input `{"value": str}`; grade recipe `exact`; thresholds 0.5 and 1.0; a frame with a text field and a Submit button; fixtures: 2 bodies, 3 grade cases (correct, wrong, empty) |
| Tool | `template-tool` | State `{"count": int}`; a frame with plus and minus buttons; check `count_in_range` as the recipe `state_field_range` on `count`; fixtures: 2 states, 2 check cases |
| Code runner | `template-runner` | Language `javascript`; the frame runs learner code in a Web Worker made from a Blob; limits from the run message; fixtures: the six runner programs of §3.5 |
| Renderer | `template-renderer` | Fence language `upper`; renders the block text in upper case; fixtures: 2 blocks |
| Ingestor | `template-ingestor` | Reads `.txt` files where a line `= Title` starts a unit; worker in `worker/main.py` with the method `ingest`; fixtures: 1 file and its expected tree |
| Audio grader | `template-audio-grader` | Reference kind `text`; worker method `audio_grade` gives score 1.0 when the recording is 0.5 s to 30 s long, else 0.0, with one error over the full recording; fixtures: one 1 s WAV of silence made with the `wave` module, its expected result |

`plugin.json` of each template has `"license": "Apache-2.0"` and `"version": "1.0.0"`.

### 3.3 Commands

| Command | Behavior |
|---|---|
| `organon plugin new --kind <kind> --id <id> [--dest <folder>]` | Copies the template of the kind to `<dest>/<id>` (default: current folder), sets `id` in `plugin.json`, exit 0. An existing target gives exit 2 and changes nothing |
| `organon plugin check <folder> [--report <file>]` | Runs every check group that applies to the kind. Writes the report to `<file>` (default `<folder>/check-report.json`) and prints it. Exit 0 when no check has `failed`; exit 1 otherwise |
| `organon plugin pack <folder> [--out <dir>]` | Runs `check` first; on a failure it stops with exit 1. Else it writes `<out>/<id>-<version>-<first 12 hex of sha256>.zip` and prints `{"archive": "<path>", "sha256": "<64 hex>"}`. The archive holds the folder content without `check-report.json`, with sorted names and fixed time stamps, so the same folder gives the same bytes |

The check tool makes no network request. It does not import the server (`organon.api`), so it works without a running server.

### 3.4 Report and check ids

Report: `{"plugin_id", "version", "kind", "contract", "checks": [{"id", "group", "status": "passed" or "failed" or "skipped", "message"}], "passed": bool}`. `passed` is true when no check has `failed`.

| Check id | Group | Kinds | Rule | Step |
|---|---|---|---|---|
| `package.manifest_valid` | package | all | `plugin.json` is valid against `manifest.schema.json` | S02A |
| `package.contract_supported` | package | all | `contract` is `<kind>@1` | S02A |
| `package.files_exist` | package | all | `frame`, `worker`, each schema path and `fixtures` exist inside the folder; no path leaves the folder | S02A |
| `package.license_spdx` | package | all | `license` is in `spdx-ids.json` | S02A |
| `schemas.valid_2020_12` | schemas | item type, tool | Each schema is valid JSON Schema 2020-12 | S02A |
| `schemas.fixtures_valid` | schemas | item type, tool | Each fixture body, answer, input and state is valid against its schema | S02A |
| `grade.fixtures_match` | grade | item type | Each grade fixture gives the expected score within 0.001, and contains the expected feedback text | S02B (skipped before) |
| `checks.fixtures_match` | checks | tool | Each check fixture gives the expected boolean | S02B (skipped before) |
| `frame.ready_3s`, `frame.round_trip`, `frame.no_network`, `frame.fits_360` | frame | item type, tool, renderer, code runner | plugin-architecture §7.1 | S02C (skipped before) |
| `runner.correct_passes`, `runner.wrong_fails`, `runner.timeout`, `runner.memory`, `runner.network_blocked`, `runner.file_isolation` | runner | code runner | plugin-architecture §7.1 | S02C (skipped before) |
| `ingestor.fixtures_match` | ingestor | ingestor | Each fixture file gives the expected leaf count, leaf titles and passage count | S02A |
| `ingestor.output_valid` | ingestor | ingestor | Each output line is valid against `ingestor-output.schema.json` | S02A |
| `ingestor.passage_in_leaf` | ingestor | ingestor | Each passage names a unit that is a leaf | S02A |
| `audio.fixtures_match` | audio | audio grader | Score within the fixture tolerance; each error start and end within 0.2 s | S02A |
| `worker.health` | worker | kinds with `worker` | The worker starts, answers `health` within 5 s and stops within 2 s after its standard input closes | S02A |

### 3.5 Fixture layout per kind

| Kind | Fixture files |
|---|---|
| Item type | `fixtures/bodies/*.json` (body); `fixtures/grade/*.json` `{"body", "answer", "input", "expected_score", "expected_feedback"?}` |
| Tool | `fixtures/states/*.json` (state); `fixtures/checks/*.json` `{"state", "check", "params", "expected": bool}` |
| Code runner | `fixtures/programs/{correct,wrong,loop,memory,network,file}.json` `{"run": <run message>, "expect": {"tests_passed": [names], "tests_failed": [names], "timed_out": bool, "memory_exceeded": bool}}` |
| Renderer | `fixtures/blocks/*.json` `{"language", "source"}` |
| Ingestor | `fixtures/files/<name>` and `fixtures/expected/<name>.json` `{"leaf_count", "leaf_titles", "passage_count"}` |
| Audio grader | `fixtures/recordings/<name>.wav` and `<name>.json` `{"reference", "expected_score", "tolerance", "expected_errors": [{"start_s", "end_s", "label"}]}` |

### 3.6 Worker process

`organon/plugins/worker_process.py` implements the worker protocol of the ledger for the kit and for the plugin host (S02D builds its pool on it):

- `WorkerProcess(plugin_dir: Path, entry: str)`: starts `sys.executable -I <entry>` with the working folder `plugin_dir` and a clean environment: `PATH`, `SYSTEMROOT` on Windows, `PYTHONIOENCODING=utf-8`, `ORGANON_PLUGIN_DIR`.
- `call(method: str, params: dict, timeout_s: float) -> dict`: writes one request line, reads one reply line; on time out it kills the process and raises `WorkerTimeout`; an `error` reply raises `WorkerError(code, message)`.
- `close()`: closes standard input and waits 2 s, then kills.

The ledger names S02D as the owner of the worker protocol shape. This step implements that shape exactly; S02D uses this module.

### 3.7 Must not change

`organon/api/`, `organon/store/`, `pscpp/`, `testes/`, `tools/verify/`, `tests/fixtures/corpus/`.

## 4. Frameworks and libraries

jsonschema 4.26.0 (moves from the `dev` extra to the main dependencies), typer 0.29.3, Python standard library `zipfile`, `hashlib`, `subprocess`, `wave`.

## 5. Files to create or change

```text
plugin-kit/  (the tree of §3.1, with the six templates)
organon/kit/__init__.py
organon/kit/report.py            Report, CheckResult, CheckStatus (StrEnum)
organon/kit/manifest.py          load_manifest(folder) -> Manifest
organon/kit/runner.py            run_checks(folder) -> Report; the group registry
organon/kit/checks/package.py  schemas.py  ingestor.py  audio.py  worker.py
organon/kit/checks/grade.py  checks.py  frame.py  runner_group.py   each returns skipped with the message "needs step S02B" or "needs step S02C"
organon/kit/new.py  organon/kit/pack.py
organon/plugins/__init__.py  organon/plugins/worker_process.py
organon/cli.py                   the plugin sub-command
pyproject.toml                   jsonschema in the main dependencies; plugin-kit/ in the package data
tests/unit/kit/test_package_checks.py  test_schema_checks.py  test_ingestor_checks.py
tests/unit/kit/test_audio_checks.py  test_pack.py  test_new.py
tests/unit/plugins/test_worker_process.py
tests/integration/test_templates_pass.py
```

## 6. Tests to write first

| Test | Proves |
|---|---|
| `test_new.py::test_copies_template_and_sets_id` | The new folder has `plugin.json` with the given id; a second call gives exit 2 |
| `test_package_checks.py::test_bad_license_fails_named_check` | `"license": "NOT-A-LICENSE"` gives `package.license_spdx` failed and the other package checks passed |
| `test_package_checks.py::test_missing_schema_file_fails` | A removed schema file gives `package.files_exist` failed |
| `test_package_checks.py::test_path_outside_folder_fails` | `"frame": "../x.html"` gives `package.files_exist` failed |
| `test_package_checks.py::test_unknown_contract_major_fails` | `"contract": "item-type@9"` gives `package.contract_supported` failed |
| `test_schema_checks.py::test_fixture_body_against_schema` | A fixture body without `prompt` gives `schemas.fixtures_valid` failed |
| `test_ingestor_checks.py::test_passage_with_parent_unit_fails` | A stub ingestor that puts a passage in a parent unit gives `ingestor.passage_in_leaf` failed |
| `test_ingestor_checks.py::test_expected_tree_matches` | The template ingestor gives `ingestor.fixtures_match` passed |
| `test_audio_checks.py::test_error_times_within_tolerance` | An expected error 0.3 s away gives `audio.fixtures_match` failed |
| `test_worker_process.py::test_health_and_close` | The template worker answers `health` and stops after `close` |
| `test_worker_process.py::test_timeout_kills_process` | A worker method that sleeps 10 s with a 1 s limit raises `WorkerTimeout` and the process is gone |
| `test_worker_process.py::test_clean_environment` | A worker that returns `os.environ` keys gives only the allowed keys |
| `test_pack.py::test_same_folder_gives_same_bytes` | Two packs of one folder give the same SHA-256 |
| `test_templates_pass.py::test_each_template_has_no_failed_check` | Each of the six templates gives `passed: true` |

## 7. VALs

Setup: [protocol §3](../verification-protocol.md#3-setup-from-a-clean-clone) with `STEP=S02A`. These VALs need no server. `NET` runs a command without network when the host allows it:

```bash
if unshare -rn true 2>/dev/null; then export NET="unshare -rn"; else export NET=""; fi
echo "NET=$NET" > "$EVIDENCE/net.txt"
```

```gherkin
Scenario: VAL_DEV_S02A_1 The kit has a contract document, schemas and a template for each kind
  # covers: SYS_STUDY_PluginKit
  Given a clean clone
  When the verifier lists the kit folder
  Then each of the six kinds has a contract document and a template with plugin.json
```

```bash
run_val.sh VAL_DEV_S02A_1.1 -- "for k in item-type tool code-runner renderer ingestor audio-grader; do test -s plugin-kit/contracts/\$k.md && test -s plugin-kit/templates/\$k/plugin.json || exit 1; done"
run_val.sh VAL_DEV_S02A_1.2 -- "for f in manifest messages grade-result ingestor-output worker-messages; do python -c \"import json,sys,jsonschema; jsonschema.Draft202012Validator.check_schema(json.load(open(sys.argv[1])))\" plugin-kit/contracts/\$f.schema.json || exit 1; done"
run_val.sh VAL_DEV_S02A_1.3 -- "grep -qi 'Do not change the core' plugin-kit/README.md && grep -q 'organon plugin check' plugin-kit/README.md"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S02A_2 Each template made with organon plugin new passes the offline check
  # covers: SYS_STUDY_PluginKit
  Given the network is off for the check command
  When the verifier makes one plugin per kind and checks it
  Then each report has passed true and no failed check
```

```bash
mkdir -p "$WORK/plugins"
run_val.sh VAL_DEV_S02A_2 -- "for k in item-type tool code-runner renderer ingestor audio-grader; do organon plugin new --kind \$k --id t-\$k --dest $WORK/plugins && \$NET organon plugin check $WORK/plugins/t-\$k --report $EVIDENCE/report-\$k.json > /dev/null && jq -e '.passed == true and ([.checks[] | select(.status == \"failed\")] | length == 0)' $EVIDENCE/report-\$k.json || exit 1; done"
```

Pass condition: exit 0. In the regression set after S02B and S02C, the same command must pass, and then the groups `grade`, `checks`, `frame` and `runner` report `passed`, not `skipped` (S02C has a VAL for this).

```gherkin
Scenario: VAL_DEV_S02A_3 A broken copy fails with the named check
  # covers: SYS_STUDY_PluginKit
  Given copies of the item-type template with one defect each
  When the verifier checks each copy
  Then the exit code is 1 and the named check has the status failed
```

```bash
for d in lic file fix; do cp -r "$WORK/plugins/t-item-type" "$WORK/plugins/bad-$d"; done
jq '.license = "NOT-A-LICENSE"' "$WORK/plugins/bad-lic/plugin.json" > "$WORK/m.json" && mv "$WORK/m.json" "$WORK/plugins/bad-lic/plugin.json"
rm "$WORK/plugins/bad-file/$(jq -r '.schemas.body' "$WORK/plugins/bad-file/plugin.json")"
F=$(ls "$WORK/plugins/bad-fix/fixtures/bodies/"*.json | head -1); jq 'del(.prompt)' "$F" > "$WORK/b.json" && mv "$WORK/b.json" "$F"
run_val.sh VAL_DEV_S02A_3.1 -- "! organon plugin check $WORK/plugins/bad-lic --report $EVIDENCE/bad-lic.json > /dev/null; jq -e '[.checks[] | select(.status == \"failed\") | .id] == [\"package.license_spdx\"]' $EVIDENCE/bad-lic.json"
run_val.sh VAL_DEV_S02A_3.2 -- "! organon plugin check $WORK/plugins/bad-file --report $EVIDENCE/bad-file.json > /dev/null; jq -e '[.checks[] | select(.status == \"failed\") | .id] | index(\"package.files_exist\") != null' $EVIDENCE/bad-file.json"
run_val.sh VAL_DEV_S02A_3.3 -- "! organon plugin check $WORK/plugins/bad-fix --report $EVIDENCE/bad-fix.json > /dev/null; jq -e '[.checks[] | select(.status == \"failed\") | .id] | index(\"schemas.fixtures_valid\") != null' $EVIDENCE/bad-fix.json"
```

Pass condition: each command exits 0. A `!` before `organon plugin check` makes the command pass only when the check exits non-zero; the `jq` part then reads the report.

```gherkin
Scenario: VAL_DEV_S02A_4 The ingestor check finds a passage outside a leaf unit
  # covers: SYS_STUDY_PluginKit
  Given a copy of the ingestor template whose worker puts every passage in the root unit
  When the verifier checks it
  Then ingestor.passage_in_leaf fails
```

```bash
cp -r "$WORK/plugins/t-ingestor" "$WORK/plugins/bad-ing"
python - "$WORK/plugins/bad-ing/worker/main.py" <<'PY'
import sys
p = sys.argv[1]
s = open(p, encoding="utf-8").read()
s += "\n\n_original_ingest = INGEST\n\ndef INGEST_ROOT(params):\n    lines = _original_ingest(params)\n    root = next(l['ref'] for l in lines if l['kind'] == 'unit' and l['parent_ref'] is None)\n    return [dict(l, unit_ref=root) if l['kind'] == 'passage' else l for l in lines]\n\nregister('ingest', INGEST_ROOT)\n"
open(p, "w", encoding="utf-8").write(s)
PY
run_val.sh VAL_DEV_S02A_4 -- "! organon plugin check $WORK/plugins/bad-ing --report $EVIDENCE/bad-ing.json > /dev/null; jq -e '[.checks[] | select(.status == \"failed\") | .id] | index(\"ingestor.passage_in_leaf\") != null' $EVIDENCE/bad-ing.json"
```

Pass condition: exit 0. The template worker must define the function `INGEST` and call `register('ingest', INGEST)` from `plugin-kit/lib/organon_worker.py`; a later `register` of the same method replaces the earlier one. The contract document `ingestor.md` states this.

```gherkin
Scenario: VAL_DEV_S02A_5 Pack gives a reproducible archive with its hash
  # covers: SYS_STUDY_PluginKit
  Given the tool template
  When the verifier packs it twice
  Then both archives have the same SHA-256, and it is the printed value and part of the file name
```

```bash
run_val.sh VAL_DEV_S02A_5 -- "A=\$(organon plugin pack $WORK/plugins/t-tool --out $WORK/pack1); B=\$(organon plugin pack $WORK/plugins/t-tool --out $WORK/pack2); H=\$(echo \"\$A\" | jq -r .sha256); test \"\$H\" = \"\$(echo \"\$B\" | jq -r .sha256)\" && test \"\$H\" = \"\$(sha256sum \$(echo \"\$A\" | jq -r .archive) | cut -d' ' -f1)\" && echo \"\$A\" | jq -e --arg h \"\${H:0:12}\" '.archive | endswith(\"t-tool-1.0.0-\" + \$h + \".zip\")'"
```

Pass condition: exit 0.

```gherkin
Scenario: VAL_DEV_S02A_6 The unit and integration tests pass
  # covers: SYS_STUDY_PluginKit
  Given the clean clone
  When the verifier runs pytest
  Then no test fails
```

```bash
run_val.sh VAL_DEV_S02A_6 -- "python -m pytest -q tests testes"
```

Pass condition: exit 0.

## 8. Out of scope

- Grade recipes and state check recipes (S02B), frame and runner checks and the harness (S02C), install through the API and the worker pool (S02D), the core item types (S02E).
- The Python runner (S13A) and the circuit board example (S14D).
- `migrate` functions between major versions; the contract documents describe them, and the first use comes with the first major version 2.
