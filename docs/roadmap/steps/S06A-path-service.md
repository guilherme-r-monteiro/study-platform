# S06A: Path schema, path versions, goal, deadline, time target, settings, active path

Wave 5. Model class: low-budget implementer (JSON Schema and version rows). Size: M. Slice: 6.

## 1. Goal

Let the agent write a learning path as one JSON document through the API, and let the platform keep each version of it.
The platform checks the document against a versioned JSON Schema and against the corpus, stores the goal, the deadline, the time target, the units, the groups and the voice settings, and keeps more than one path per subject with one active path.

- System requirements delivered: `SYS_STUDY_PathSchema`, `SYS_STUDY_PathAccept` (store; S06C shows it in the browser), `SYS_STUDY_PathErrors`, `SYS_STUDY_PathUpdate` (path versions; S06B keeps the items), `SYS_STUDY_PathGoal`, `SYS_STUDY_PathUnits`, `SYS_STUDY_PathChoice` (API; S06C adds the view), `SYS_STUDY_TimeTarget`, `SYS_STUDY_VoiceSettings` (storage; S06C adds the view).
- Acceptance scenarios moved forward: `VAL_STUDY_GoalShapesPath`, `VAL_STUDY_SetUpPathWithAgent`.

## 2. Depends on

| Step | What it gives |
|---|---|
| S03B | Units with ids, `is_leaf` and titles; `get_outline`; the `unit` table |
| S02D (through S03B) | The `path` table with the columns of [data-model.md §2.2](../../architecture/data-model.md); `path_plugin`; the rule that the core item types are enabled for each path at its creation (S02D gives the function `organon.plugins.host.enable_core_types(conn, path_id)`) |
| S01A | Operation registry, error shape, `RegistryFile.set_active`, the clock, migrations |

## 3. Architecture slice

Components: `CMP_PathService` ([components-and-allocation.md](../../architecture/components-and-allocation.md)).
Read first: [agent-api.md §2.3](../../architecture/agent-api.md), [data-model.md §2.2](../../architecture/data-model.md), [decision 0011](../../decisions/0011-path-as-json-document-through-the-api.md), README [§8](../README.md#8-api-conventions-for-every-step) and [§8.1](../README.md#81-interface-ledger).

### 3.1 The path document, schema version 1

File: `organon/paths/schemas/path-v1.schema.json`, JSON Schema 2020-12, `$id` `https://organon.local/schemas/path-v1.json`, `additionalProperties: false` at each level.

| Field | Type and rule |
|---|---|
| `schema_version` | const `1` |
| `id` | string, kebab-case `^[a-z0-9]+(-[a-z0-9]+)*$`, 1 to 64 chars. It is the `path_id` |
| `title` | string, 1 to 200 chars |
| `goal` | string, 1 to 500 chars |
| `deadline` | optional string, format `date` (`YYYY-MM-DD`) |
| `time_target` | object: `valid_from` (date), `minutes` (object with the keys `mon`, `tue`, `wed`, `thu`, `fri`, `sat`, `sun`, each an integer 0 to 1440; all 7 required) |
| `desired_retention` | optional number, 0.80 to 0.95; default 0.90 |
| `units` | array of unit ids (string), 1 to 5000 items, unique |
| `groups` | optional array of `{"group_id": string, "kind": "confusable" or "skill", "member_kind": "unit" or "item", "members": [string, 2 or more, unique]}` |
| `voice` | optional `{"voice": string 1 to 64, "language": BCP 47 string 2 to 35}` |

Checks after the schema, in `organon/paths/validate.py`, each with a JSON pointer into the document:

| Check | Code | Field example |
|---|---|---|
| Each unit id exists in the subject | `unknown_unit` | `/units/3` |
| Each unit is a leaf unit | `not_leaf_unit` | `/units/0` |
| Each group member of kind `unit` is in `units` | `unknown_unit` | `/groups/0/members/1` |
| Each group member of kind `item` exists and belongs to this path (only for a path that exists) | `unknown_item` | `/groups/1/members/0` |
| `group_id` values are unique | `schema_violation` | `/groups/2/group_id` |

`validate(document) -> list[PathError]` returns every error, not only the first. Schema errors come from `jsonschema.Draft202012Validator(schema, format_checker=FormatChecker()).iter_errors`, with the pointer from `error.absolute_path` and the code `schema_violation`.

### 3.2 Operations

All errors use the shape of README §8. For path documents, `field` is a JSON pointer into the document (`/units/3`).

| Operation | Who | Writes | Input | Output |
|---|---|---|---|---|
| `get_path_schema` | A | no | `{"version": 1}` | `{"version": 1, "schema": {...}}`; an unknown version gives 404 `unknown_schema_version` |
| `put_path` | A | yes | `{"subject_id", "document": {...}, "base_version"?: int}` | `{"path_id", "version"}`. A new `id` gives version 1. A known `id` gives the next version. When `base_version` is given and it is not the current version: 409 `version_conflict`. Errors: 422 with each `PathError` |
| `get_path` | A, W | no | `{"subject_id", "path_id", "version"?: int}` | `{"path_id", "subject_id", "version", "current_version", "title", "goal", "deadline", "desired_retention", "time_target": {"valid_from", "minutes"}, "time_target_history": [{"valid_from", "minutes"}], "voice": {"voice", "language"} or null, "units": [{"unit_id", "ordinal", "title", "minutes"}], "groups": [...], "active": bool, "submitted_at"}` |
| `list_paths` | A, W | no | `{"subject_id"}` | `{"paths": [{"path_id", "title", "goal", "deadline", "version", "unit_count", "active"}]}` |
| `set_active_path` | W | yes | `{"subject_id", "path_id"}` | `{"subject_id", "path_id"}` |
| `update_path_settings` | W | yes | `{"subject_id", "path_id", "deadline"?: date or null, "time_target"?: {"valid_from", "minutes"}, "voice"?: {"voice", "language"}, "desired_retention"?: number}` | The settings part of `get_path`: `{"path_id", "deadline", "desired_retention", "time_target", "voice"}` |

Rules:

1. `put_path` stores the full document in `path_version`, rewrites `path_unit` and `path_group` rows for the new version, updates `path` (`title`, `goal`, `deadline`, `desired_retention`, `voice`, `voice_language`, `current_version`), and adds `time_target` rows when the document `time_target` differs from the current one. All in one transaction.
2. On version 1, `put_path` calls `enable_core_types(conn, path_id)` (S02D).
3. A settings change never makes a new path version. It changes `path` and adds `time_target` rows. Old `time_target` rows stay (`SYS_STUDY_TimeTarget`).
4. The current time target for a day is the row with the highest `valid_from` that is on or before that day.
5. The active path is in `registry.json` (`RegistryFile.set_active`). `list_subjects` now fills `paths` with `{"path_id", "title", "active"}`.
6. `put_path` calls the hook `organon.paths.hooks.after_new_version(conn, path_id, version, unit_ids)`. In this step the hook does nothing. S06B makes it retire and restore items.

### 3.3 Tables (migration `0600_paths.sql`, the next free number)

| Table | Columns |
|---|---|
| `path_version` | `path_id TEXT`, `version INTEGER`, `document_json TEXT NOT NULL`, `submitted_at TEXT NOT NULL`, primary key (`path_id`, `version`) |
| `path_unit` | `path_id`, `version`, `ordinal INTEGER`, `unit_id TEXT REFERENCES unit(id)`, primary key (`path_id`, `version`, `ordinal`) |
| `path_group` | `path_id`, `version`, `group_id`, `kind TEXT CHECK (kind IN ('confusable','skill'))`, `member_kind TEXT CHECK (member_kind IN ('unit','item'))`, `member_id TEXT` |
| `time_target` | `path_id`, `weekday INTEGER CHECK (weekday BETWEEN 0 AND 6)` (0 = Monday), `minutes INTEGER CHECK (minutes BETWEEN 0 AND 1440)`, `valid_from TEXT`, primary key (`path_id`, `weekday`, `valid_from`) |

The `path` table already exists from S02D. If a column of [data-model.md §2.2](../../architecture/data-model.md) is missing from it, this migration adds it with `ALTER TABLE path ADD COLUMN`.

### 3.4 Must not change

`pscpp/`, `painel/`, `scripts/`, `testes/`, `tools/verify/`, `tests/fixtures/corpus/`, the corpus tables and operations of S03A and S03B, the plugin tables of S02D (only reads them and calls `enable_core_types`).

## 4. Frameworks and libraries

jsonschema 4.26.0 (already in the `dev` extra; move it to the main dependencies in this step), pydantic 2.14.4, fastapi 0.165.1. No new package.

## 5. Files to create or change

```text
organon/paths/__init__.py
organon/paths/schemas/path-v1.schema.json
organon/paths/validate.py          validate(document, conn, path_exists) -> list[PathError]
organon/paths/service.py           put_path, get_path, list_paths, set_active_path, update_path_settings, current_time_target(conn, path_id, day)
organon/paths/hooks.py             after_new_version (no-op in this step)
organon/ops/paths.py               the six operations
organon/ops/subjects.py            list_subjects fills paths
organon/store/migrations/0600_paths.sql
pyproject.toml                     jsonschema in the main dependencies
tests/unit/paths/test_schema.py
tests/unit/paths/test_validate.py
tests/unit/paths/test_time_target.py
tests/integration/test_paths_api.py
tests/fixtures/paths/valid-v1.json  tests/fixtures/paths/invalid-v1.json
```

## 6. Tests to write first

| Test | Proves |
|---|---|
| `test_schema.py::test_schema_is_valid_2020_12` | `Draft202012Validator.check_schema` passes on the schema file |
| `test_schema.py::test_valid_fixture_passes` | `valid-v1.json` gives no error |
| `test_validate.py::test_every_error_has_its_pointer` | `invalid-v1.json` (missing `goal`, `desired_retention` 0.99, `units/1` unknown, `units/2` a parent unit) gives exactly the pointers `""` (required `goal`), `/desired_retention`, `/units/1`, `/units/2` with the codes `schema_violation`, `schema_violation`, `unknown_unit`, `not_leaf_unit` |
| `test_validate.py::test_group_member_not_in_units` | A confusable group with a unit that is not in `units` gives `/groups/0/members/1` |
| `test_time_target.py::test_current_target_is_latest_valid_row` | Rows valid from 2026-12-01 (30 min) and 2026-12-10 (45 min) give 30 on 2026-12-09 and 45 on 2026-12-10 |
| `test_paths_api.py::test_put_path_twice_gives_version_2_and_keeps_version_1` | Two `put_path` calls with the same `id` give versions 1 and 2; `get_path` with `version: 1` returns the first units |
| `test_paths_api.py::test_base_version_conflict` | `base_version: 1` after version 2 exists gives 409 `version_conflict` |
| `test_paths_api.py::test_settings_change_adds_time_target_rows_and_no_version` | `update_path_settings` with a new time target leaves `current_version` the same and adds 7 rows |
| `test_paths_api.py::test_two_paths_and_active_choice` | Two paths over one corpus; `set_active_path` changes `active` in `list_paths` and in `list_subjects` |
| `test_paths_api.py::test_core_item_types_enabled_on_new_path` | After version 1, `get_item_types` lists `flashcard@1`, `choice@1` and `typed-answer@1` |

## 7. VALs

Setup: [protocol §3](../verification-protocol.md#3-setup-from-a-clean-clone) with `STEP=S06A`, then:

```bash
serve.sh start
api() { curl -s -X POST -H 'content-type: application/json' -d "$2" "http://127.0.0.1:$ORGANON_PORT/api/v1/$1"; }
apis() { curl -s -o "$EVIDENCE/last.json" -w '%{http_code}' -X POST -H 'content-type: application/json' -d "$2" "http://127.0.0.1:$ORGANON_PORT/api/v1/$1"; }
export -f api apis
cat > "$WORK/SEED_SUBJECT.json" <<'JSON'
{"steps": [
  {"op": "create_subject", "body": {"title": "Spanish", "language": "es"}, "save": {"subject": ".subject_id"}}
]}
JSON
cat > "$WORK/SEED_CORPUS.json" <<'JSON'
{"steps": [
  {"op": "add_source", "body": {"subject_id": "${subject}", "file_path": "${PWD}/tests/fixtures/corpus/es-quijote.md", "type": "text", "language": "es", "title": "Don Quijote, capítulos 1 a 3"}, "save": {"source": ".source_id", "job": ".job_id"}},
  {"op": "get_job", "body": {"job_id": "${job}"}, "until": ".state == \"done\"", "timeout_s": 300},
  {"op": "get_outline", "body": {"subject_id": "${subject}", "source_id": "${source}"}, "expect": "[.. | objects | select(.is_leaf == true)] | length >= 3",
   "save": {"leaf1": "[.. | objects | select(.is_leaf == true)][0].unit_id", "leaf2": "[.. | objects | select(.is_leaf == true)][1].unit_id"}},
  {"op": "get_unit", "body": {"subject_id": "${subject}", "unit_id": "${leaf1}", "format": "passages"}, "save": {"p1": ".passages[0].passage_id"}},
  {"op": "get_unit", "body": {"subject_id": "${subject}", "unit_id": "${leaf2}", "format": "passages"}, "save": {"p2": ".passages[0].passage_id", "q2": ".passages[0].text[0:30]"}}
]}
JSON
cat > "$WORK/SEED_PATH.json" <<'JSON'
{"steps": [
  {"op": "put_path", "body": {"subject_id": "${subject}", "document": {
    "schema_version": 1, "id": "spanish-travel", "title": "Spanish", "goal": "travel",
    "time_target": {"valid_from": "2026-12-01", "minutes": {"mon": 30, "tue": 30, "wed": 30, "thu": 30, "fri": 30, "sat": 30, "sun": 30}},
    "units": ["${leaf1}", "${leaf2}"]}}, "save": {"path": ".path_id"}},
  {"op": "set_active_path", "body": {"subject_id": "${subject}", "path_id": "${path}"}}
]}
JSON
apiseq.py "$WORK/SEED_SUBJECT.json" --vars "$EVIDENCE/vars.json"
apiseq.py "$WORK/SEED_CORPUS.json" --vars "$EVIDENCE/vars.json"
S=$(jq -r .subject "$EVIDENCE/vars.json"); L1=$(jq -r .leaf1 "$EVIDENCE/vars.json"); L2=$(jq -r .leaf2 "$EVIDENCE/vars.json")
L3=$(api get_outline "{\"subject_id\": \"$S\"}" | jq -r '[.. | objects | select(.is_leaf == true)][2].unit_id')
P0=$(api get_outline "{\"subject_id\": \"$S\"}" | jq -r '[.. | objects | select(.is_leaf == false)][0].unit_id')
```

The seed files are the JSON of [protocol §7.3](../verification-protocol.md#73-seeds), saved to `$WORK/<seed name>.json`.

```gherkin
Scenario: VAL_DEV_S06A_1 The path schema is versioned JSON Schema
  # covers: SYS_STUDY_PathSchema
  Given the server runs
  When the agent asks for the path schema of version 1
  Then the response is a JSON Schema 2020-12 that the verifier can compile
  And an unknown schema version gives 404
```

```bash
run_val.sh VAL_DEV_S06A_1.1 -- "api get_path_schema '{\"version\": 1}' | jq '.schema' > $EVIDENCE/path-schema.json && jq -e '.[\"\$schema\"] | contains(\"2020-12\")' $EVIDENCE/path-schema.json && python -c 'import json,jsonschema,sys; jsonschema.Draft202012Validator.check_schema(json.load(open(sys.argv[1])))' $EVIDENCE/path-schema.json"
run_val.sh VAL_DEV_S06A_1.2 -- "test \$(apis get_path_schema '{\"version\": 99}') = 404"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S06A_2 A valid path is stored with its goal, units, time target and voice
  # covers: SYS_STUDY_PathAccept, SYS_STUDY_PathGoal, SYS_STUDY_PathUnits, SYS_STUDY_TimeTarget, SYS_STUDY_VoiceSettings
  Given a subject with the fixture corpus
  When the agent puts the path of SEED_PATH with a deadline and a voice
  Then get_path returns the goal, the deadline, the two units in order, 30 minutes for each weekday and the voice
```

```bash
DOC="{\"schema_version\": 1, \"id\": \"spanish-travel\", \"title\": \"Spanish\", \"goal\": \"travel\", \"deadline\": \"2027-02-05\", \"time_target\": {\"valid_from\": \"2026-12-01\", \"minutes\": {\"mon\": 30, \"tue\": 30, \"wed\": 30, \"thu\": 30, \"fri\": 30, \"sat\": 30, \"sun\": 30}}, \"units\": [\"$L1\", \"$L2\"], \"voice\": {\"voice\": \"ef_dora\", \"language\": \"es\"}}"
run_val.sh VAL_DEV_S06A_2.1 -- "api put_path '{\"subject_id\": \"$S\", \"document\": $DOC}' | jq -e '.path_id == \"spanish-travel\" and .version == 1'"
run_val.sh VAL_DEV_S06A_2.2 -- "api get_path '{\"subject_id\": \"$S\", \"path_id\": \"spanish-travel\"}' | tee $EVIDENCE/path.json | jq -e '.goal == \"travel\" and .deadline == \"2027-02-05\" and ([.units[].unit_id] == [\"$L1\", \"$L2\"]) and (.time_target.minutes | [.[]] | all(. == 30)) and .voice.voice == \"ef_dora\" and .voice.language == \"es\" and .desired_retention == 0.9'"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S06A_3 A path that breaks the schema gets each error with its JSON pointer
  # covers: SYS_STUDY_PathErrors
  Given the server runs
  When the agent puts a path without a goal, with retention 0.99, with an unknown unit and with a parent unit
  Then the status is 422 and the errors have exactly the 4 pointers, each with a code and a message
  And no path with that id exists
```

```bash
BAD="{\"schema_version\": 1, \"id\": \"bad-path\", \"title\": \"Bad\", \"desired_retention\": 0.99, \"time_target\": {\"valid_from\": \"2026-12-01\", \"minutes\": {\"mon\": 30, \"tue\": 30, \"wed\": 30, \"thu\": 30, \"fri\": 30, \"sat\": 30, \"sun\": 30}}, \"units\": [\"$L1\", \"u-does-not-exist\", \"$P0\"]}"
run_val.sh VAL_DEV_S06A_3.1 -- "test \$(apis put_path '{\"subject_id\": \"$S\", \"document\": $BAD}') = 422 && jq -e '([.errors[].field] | sort) == ([\"\", \"/desired_retention\", \"/units/1\", \"/units/2\"] | sort) and (.errors | all(.code != null and (.message | length) > 0)) and ([.errors[] | select(.field == \"/units/1\") | .code] == [\"unknown_unit\"]) and ([.errors[] | select(.field == \"/units/2\") | .code] == [\"not_leaf_unit\"])' $EVIDENCE/last.json"
run_val.sh VAL_DEV_S06A_3.2 -- "test \$(apis get_path '{\"subject_id\": \"$S\", \"path_id\": \"bad-path\"}') = 404"
```

Pass condition: each command exits 0. The pointer `""` is the document root, where the required `goal` is missing.

```gherkin
Scenario: VAL_DEV_S06A_4 A new version keeps the earlier version
  # covers: SYS_STUDY_PathUpdate, SYS_STUDY_PathUnits
  Given the path spanish-travel at version 1
  When the agent puts the same id with the units leaf1 and leaf3
  Then the path is at version 2 with the new units
  And version 1 is still readable with its units
  And a put with base_version 1 now gives 409 version_conflict
```

```bash
DOC2=$(jq -c --arg l3 "$L3" '.units = [.units[0], $l3]' <<< "$DOC")
run_val.sh VAL_DEV_S06A_4.1 -- "api put_path '{\"subject_id\": \"$S\", \"document\": $DOC2}' | jq -e '.version == 2'"
run_val.sh VAL_DEV_S06A_4.2 -- "api get_path '{\"subject_id\": \"$S\", \"path_id\": \"spanish-travel\"}' | jq -e '.version == 2 and .current_version == 2 and [.units[].unit_id] == [\"$L1\", \"$L3\"]'"
run_val.sh VAL_DEV_S06A_4.3 -- "api get_path '{\"subject_id\": \"$S\", \"path_id\": \"spanish-travel\", \"version\": 1}' | jq -e '[.units[].unit_id] == [\"$L1\", \"$L2\"]'"
run_val.sh VAL_DEV_S06A_4.4 -- "test \$(apis put_path '{\"subject_id\": \"$S\", \"base_version\": 1, \"document\": $DOC}') = 409 && jq -e '.errors[0].code == \"version_conflict\"' $EVIDENCE/last.json"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S06A_5 Two paths with two goals keep only their own units, and the learner chooses the active one
  # covers: SYS_STUDY_PathChoice, SYS_STUDY_PathGoal, SYS_STUDY_PathUnits
  Given the path spanish-travel
  When the agent puts the path spanish-test with the goal "written test" and only leaf3
  And the web interface sets spanish-test as the active path
  Then list_paths shows both paths, each with its goal and unit count, and only spanish-test is active
  And list_subjects shows the same active path
```

```bash
DOC3="{\"schema_version\": 1, \"id\": \"spanish-test\", \"title\": \"Spanish test\", \"goal\": \"written test\", \"time_target\": {\"valid_from\": \"2026-12-01\", \"minutes\": {\"mon\": 20, \"tue\": 20, \"wed\": 20, \"thu\": 20, \"fri\": 20, \"sat\": 0, \"sun\": 0}}, \"units\": [\"$L3\"]}"
run_val.sh VAL_DEV_S06A_5.1 -- "api put_path '{\"subject_id\": \"$S\", \"document\": $DOC3}' | jq -e '.version == 1'"
run_val.sh VAL_DEV_S06A_5.2 -- "api set_active_path '{\"subject_id\": \"$S\", \"path_id\": \"spanish-test\"}' | jq -e '.path_id == \"spanish-test\"'"
run_val.sh VAL_DEV_S06A_5.3 -- "api list_paths '{\"subject_id\": \"$S\"}' | jq -e '(.paths | length) == 2 and ([.paths[] | select(.active)] | map(.path_id)) == [\"spanish-test\"] and ([.paths[] | select(.path_id == \"spanish-test\")][0] | .goal == \"written test\" and .unit_count == 1) and ([.paths[] | select(.path_id == \"spanish-travel\")][0].goal == \"travel\")'"
run_val.sh VAL_DEV_S06A_5.4 -- "api get_path '{\"subject_id\": \"$S\", \"path_id\": \"spanish-test\"}' | jq -e '[.units[].unit_id] == [\"$L3\"]'"
run_val.sh VAL_DEV_S06A_5.5 -- "api list_subjects '{}' | jq -e '[.subjects[] | select(.subject_id == \"$S\") | .paths[] | select(.active) | .path_id] == [\"spanish-test\"]'"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S06A_6 Settings change the deadline, the time target and the voice without a new version
  # covers: SYS_STUDY_TimeTarget, SYS_STUDY_VoiceSettings, SYS_STUDY_PathGoal
  Given the path spanish-travel at version 2
  When the web interface sets a new deadline, 45 minutes from 2026-12-10 and the voice em_alex
  Then the version stays 2, the current target is 45 minutes, the history keeps the 30-minute rows and the voice is em_alex
```

```bash
run_val.sh VAL_DEV_S06A_6.1 -- "api update_path_settings '{\"subject_id\": \"$S\", \"path_id\": \"spanish-travel\", \"deadline\": \"2027-03-01\", \"time_target\": {\"valid_from\": \"2026-12-10\", \"minutes\": {\"mon\": 45, \"tue\": 45, \"wed\": 45, \"thu\": 45, \"fri\": 45, \"sat\": 45, \"sun\": 45}}, \"voice\": {\"voice\": \"em_alex\", \"language\": \"es\"}}' | jq -e '.deadline == \"2027-03-01\" and .voice.voice == \"em_alex\"'"
run_val.sh VAL_DEV_S06A_6.2 -- "api _test/clock '{\"now\": \"2026-12-11T08:00:00-03:00\"}' > /dev/null && api get_path '{\"subject_id\": \"$S\", \"path_id\": \"spanish-travel\"}' | jq -e '.current_version == 2 and .time_target.valid_from == \"2026-12-10\" and .time_target.minutes.mon == 45 and ([.time_target_history[].valid_from] | index(\"2026-12-01\") != null)'"
run_val.sh VAL_DEV_S06A_6.3 -- "api _test/clock_reset '{}' > /dev/null"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S06A_7 SEED_PATH runs and the tests pass
  # covers: SYS_STUDY_PathAccept, SYS_STUDY_PathSchema
  Given a new subject with the fixture corpus
  When the verifier runs SEED_SUBJECT, SEED_CORPUS and SEED_PATH
  Then each seed step passes
  And pytest passes on the new and the old tests
```

```bash
run_val.sh VAL_DEV_S06A_7.1 -- "apiseq.py $WORK/SEED_SUBJECT.json --vars $EVIDENCE/vars7.json && apiseq.py $WORK/SEED_CORPUS.json --vars $EVIDENCE/vars7.json && apiseq.py $WORK/SEED_PATH.json --vars $EVIDENCE/vars7.json"
run_val.sh VAL_DEV_S06A_7.2 -- "python -m pytest -q tests testes"
```

Pass condition: each command exits 0.

After the last VAL: `serve.sh stop`.

## 8. Out of scope

- Items and what a new version does to them (S06B).
- The Path setup section and the browser view of a path (S06C).
- Use of the time target in the roadmap (S11A) and of the deadline in the scheduler (S07A).
- Speech files for the voice (S08B).
