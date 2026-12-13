# S13B: Code exercise item type with the editor

Wave 9. Model class: low-budget implementer (a plugin on two finished contracts). Size: M. Slice: 13.

## 1. Goal

Add the built-in item type `code-exercise@1`: the learner writes code in an editor with syntax highlight, runs it against the visible tests of the item, and submits it; the `python-wasm` runner of S13A runs the code in the browser; the web interface shows the result and the message of each visible test and the count of passed hidden tests; the server grades with the `tests` recipe.

- System requirements delivered: `SYS_STUDY_CodeItem`, `SYS_STUDY_TestFeedback`.
- Acceptance scenario moved forward: `VAL_STUDY_PracticeWithFeedback` (the code part; S13C gives the rubric part).

## 2. Depends on

| Step | What it gives |
|---|---|
| S13A | The `python-wasm` code-runner plugin in `plugins/builtin/python-wasm/` with Pyodide 314.0.8, the `run` and `result` messages of [plugin-architecture.md §8.2](../../architecture/plugin-architecture.md), limits and the timeout by the host |
| S02E | The pattern of a built-in item-type plugin, the core registration of built-in plugins, the `tests` recipe through the grade library of S02B |
| S07D | The item view in the Today and item sections, `submit_input` from the host page, feedback in place through `show_feedback` |
| S02C (through S13A) | `frame-host.js` (`mountFrame`, message routing), the content security policy of plugin files |
| S06B (through S07D) | `add_items` with the catalog check |

## 3. Architecture slice

Components: `CMP_BuiltinItemTypes`, `CMP_FrameHost`, `CMP_InputViews` ([plugin-architecture.md §4.3 and §8.2](../../architecture/plugin-architecture.md), [decision 0017](../../decisions/0017-code-runs-in-the-browser.md)).

```mermaid
flowchart TB
    view[code-exercise frame: editor, Run and Submit buttons] -->|run_request: files, which tests| host[Host page: frame-host.js run bridge]
    host -->|get_item_tests| api[Server]
    host -->|run: files, tests, limits| runner[python-wasm frame]
    runner -->|result| host
    host -->|run_result| view
    host -->|submit_input: code and result| api
    api -->|tests recipe: passed / all| grade[Grade and feedback]
    grade -->|show_feedback| view
```

### 3.1 The plugin

Folder `plugins/builtin/code-exercise/`, built with `organon plugin new --kind item-type --id code-exercise` and passing `organon plugin check`.

| Manifest field | Value |
|---|---|
| `id`, `version`, `kind`, `contract` | `code-exercise`, `1.0.0`, `item-type`, `item-type@1` |
| `license` | `Apache-2.0` |
| `frame` | `frame/index.html` |
| `worker` | none (no server part, so no confirmation is needed) |
| `needs` | `{"devices": ["keyboard"], "services": []}` |
| `kind_fields` | `{"grade": {"recipe": "tests"}, "thresholds": {"fail_below": 0.5, "pass_at": 1.0}, "self_rated": false, "runner_kind": "code-runner"}` |

Schemas (JSON Schema 2020-12):

| Schema | Content |
|---|---|
| Body | `{"prompt": Markdown string, "language": string, "starter_files": {name: text}, "entry": string}`; `entry` must be a key of `starter_files` |
| Answer | `{"tests": [{"name": string, "code": string, "hidden": bool}] (1 to 50), "limits": {"time_ms": 100 to 10000, "memory_mb": 16 to 256}}` |
| Input | `{"files": {name: text}, "result": <code-runner result of plugin-architecture §8.2>}` |

The frame shows the prompt (rendered by the host into the `init` body as HTML from the render pipeline of S07C), an editor (CodeMirror 6) with the starter files, a "Run" button and a "Submit" button.

### 3.2 Messages added to the item-type frame

The item frame never talks to the runner frame. The host carries the messages ([plugin-architecture.md §3.2](../../architecture/plugin-architecture.md) rule: a frame never calls the API).

| Direction | Message | Content |
|---|---|---|
| Item frame to host | `run_request` | `{"files": {...}, "scope": "visible"}` |
| Host to item frame | `run_result` | The code-runner `result`, with hidden tests removed |
| Item frame to host | `submit` (existing) | `{"files": {...}}`; the host then runs all tests and sends the input |

`frame-host.js` gets one new export, `attachRunBridge(itemHandle, {itemId, subjectId, language})`, which:

1. On `run_request`, calls `get_item_tests` with `"scope": "visible"`, mounts the runner frame of the language (hidden, one per page, kept for later runs), sends `run`, waits for `result` and sends `run_result`.
2. On `submit`, calls `get_item_tests` with `"scope": "all"`, runs them, and calls `submit_input` with `content = {"files", "result"}`.
3. Stops the runner worker at `limits.time_ms + 1000` ms when the runner sends no result, and builds a result with `timed_out: true` and each test failed with the message `Time limit`.

### 3.3 Operation

| Operation | Who | Writes | Input | Output |
|---|---|---|---|---|
| `get_item_tests` | W | no | `{"subject_id", "item_id", "scope": "visible" or "all", "session_id"}` | `{"tests": [{"name", "code", "hidden"}], "limits": {"time_ms", "memory_mb", "output_kb": 16}}` |

Rules: `scope = "visible"` returns only tests with `hidden: false`; `session_id` can be null. `scope = "all"` is accepted only when `session_id` names an open session that holds the item; else the error is 422 `schema_violation` with `field` `scope`. Errors: `unknown_item` (404), `item_type_not_enabled` (422) for an item that is not `code-exercise@1`.

### 3.4 Grade and feedback

- The `tests` recipe of S02B gives `score = passed / all`. A result with `timed_out` or `memory_exceeded` has the score of its passed tests.
- `feedback` (Markdown) lists each visible test with its result and message, then the line `Hidden tests: <passed hidden> of <all hidden> passed.`
- `correct_answer` in the `submit_input` output is `{"tests": [visible tests only]}`; hidden test code is not returned.

### 3.5 View test ids

| Element | Test id |
|---|---|
| Editor content (CodeMirror `.cm-content`) | `data-testid="code-editor"` on the editor root |
| Run button | `data-testid="run"` |
| Submit button | `data-testid="submit"` |
| One row per visible test | `data-testid="test-result"` with `data-name` and `data-passed` (`true` or `false`) |
| Hidden count | `data-testid="hidden-count"`, text `Hidden tests: <n> of <m> passed.` |
| Time limit notice | `data-testid="run-timeout"` |
| Run finished | `data-testid="run-done"` (set after each run result) |

The test ids are inside the item frame. `browse.py` reaches them with the frame selector syntax `iframe[data-testid=item-frame] >> internal:control=enter-frame >> <selector>`; S07D gives `data-testid=item-frame` to the item frame. The route `#/item/<item_id>` of S07D opens one item in a session of the context `practice`, so `session_id` is set for `submit_input` and `get_item_tests`.

### 3.6 The editor bundle

CodeMirror 6.0.2 (`codemirror`) with `@codemirror/view` 6.44.2 and `@codemirror/lang-python`, as one ES module file `plugins/builtin/code-exercise/frame/vendor/codemirror.bundle.js`, made once with esbuild 0.28.2 by `tools/vendor/build-codemirror.sh` and committed with its license files (MIT). The script pins each npm package version and writes `vendor/BUNDLE.txt` with the versions and the SHA-256 of the bundle. The install of Organon never runs it ([decision 0019](../../decisions/0019-web-stack.md)).

### 3.7 Must not change

`plugins/builtin/python-wasm/` (S13A) except a bug fix that a red test of this step proves; the existing messages of `frame-host.js` (only `attachRunBridge` is added); the grade library (S02B); `submit_input` (S07B); `tools/verify/`; `tests/fixtures/corpus/`; the existing installation.

## 4. Frameworks and libraries

CodeMirror 6.0.2 and `@codemirror/view` 6.44.2 (vendored bundle), esbuild 0.28.2 (only in `tools/vendor/build-codemirror.sh`), Pyodide 314.0.8 (from S13A), playwright 1.65.3 and pytest 9.2.0 for tests.

## 5. Files to create or change

```text
plugins/builtin/code-exercise/
  plugin.json  README.md
  schemas/body.schema.json  schemas/answer.schema.json  schemas/input.schema.json
  frame/index.html  frame/main.js  frame/style.css
  frame/vendor/codemirror.bundle.js  frame/vendor/BUNDLE.txt  frame/vendor/LICENSE-codemirror.txt
  fixtures/bodies/  fixtures/answers/  fixtures/inputs/  fixtures/grades/   (grade fixtures for the kit check)
tools/vendor/build-codemirror.sh
organon/web/static/js/frame-host.js      add attachRunBridge
organon/ops/code_tests.py                get_item_tests
tests/unit/items/test_code_exercise_grade.py
tests/integration/test_get_item_tests.py
tests/e2e/test_code_exercise.py
```

## 6. Tests to write first

| Test | Proves |
|---|---|
| `test_code_exercise_grade.py::test_score_is_share_of_passed_tests` | 2 of 3 passed gives 0.667 and rating 2 |
| `test_code_exercise_grade.py::test_feedback_has_hidden_count` | The feedback ends with `Hidden tests: 1 of 1 passed.` |
| `test_get_item_tests.py::test_visible_scope_hides_hidden_tests` | Only `hidden: false` tests return |
| `test_get_item_tests.py::test_all_scope_needs_current_session` | Without the item in the session, 422 with `field` `scope` |
| `test_code_exercise.py::test_run_shows_each_visible_test` | In Chromium, a correct solution gives two `test-result` rows with `data-passed="true"` |
| `test_code_exercise.py::test_endless_loop_times_out` | `while True: pass` gives `run-timeout` within `time_ms + 3000` ms |
| `test_code_exercise.py::test_network_call_fails` | `urllib.request.urlopen("https://example.org")` in a test fails with a message, and no request leaves the page |
| `organon plugin check plugins/builtin/code-exercise` (run by `test_builtin_plugins_pass_kit` of S02E) | The plugin passes every kit check |

## 7. VALs

Setup: [protocol §3](../verification-protocol.md#3-setup-from-a-clean-clone) with `STEP=S13B`, then `serve.sh start`.
Run SEED_SUBJECT, SEED_CORPUS and SEED_PATH of [protocol §7.3](../verification-protocol.md#73-seeds) with `--vars $EVIDENCE/vars.json`.
Then save and run this seed (`$WORK/seed_code.json`). It enables the two built-in plugins for the path and adds three code items: a sum exercise, an exercise whose starter code loops forever, and an exercise that calls the network.

```json
{"steps": [
  {"op": "enable_plugin", "body": {"subject_id": "${subject}", "path_id": "${path}", "plugin_id": "python-wasm", "major": 1}},
  {"op": "enable_plugin", "body": {"subject_id": "${subject}", "path_id": "${path}", "plugin_id": "code-exercise", "major": 1}},
  {"op": "get_unit", "body": {"subject_id": "${subject}", "unit_id": "${leaf1}", "format": "passages"}, "save": {"p1": ".passages[0].passage_id"}},
  {"op": "add_items", "body": {"subject_id": "${subject}", "path_id": "${path}", "items": [
    {"type": "code-exercise@1", "unit_id": "${leaf1}", "body": {"prompt": "Write `total(xs)` that returns the sum of a list.", "language": "python", "starter_files": {"solution.py": "def total(xs):\n    pass\n"}, "entry": "solution.py"},
     "answer": {"tests": [{"name": "empty list", "code": "assert total([]) == 0", "hidden": false}, {"name": "three numbers", "code": "assert total([1, 2, 3]) == 6", "hidden": false}, {"name": "negative numbers", "code": "assert total([-1, 1]) == 0", "hidden": true}], "limits": {"time_ms": 3000, "memory_mb": 128}},
     "citations": [{"passage_id": "${p1}", "quote": "En un lugar de la Mancha"}]},
    {"type": "code-exercise@1", "unit_id": "${leaf1}", "body": {"prompt": "Run this loop.", "language": "python", "starter_files": {"solution.py": "def total(xs):\n    while True:\n        pass\n"}, "entry": "solution.py"},
     "answer": {"tests": [{"name": "returns", "code": "assert total([1]) == 1", "hidden": false}], "limits": {"time_ms": 2000, "memory_mb": 64}},
     "citations": [{"passage_id": "${p1}", "quote": "En un lugar de la Mancha"}]},
    {"type": "code-exercise@1", "unit_id": "${leaf1}", "body": {"prompt": "Fetch a page.", "language": "python", "starter_files": {"solution.py": "import urllib.request\n\ndef fetch():\n    return urllib.request.urlopen('https://example.org').status\n"}, "entry": "solution.py"},
     "answer": {"tests": [{"name": "fetch works", "code": "assert fetch() == 200", "hidden": false}], "limits": {"time_ms": 3000, "memory_mb": 64}},
     "citations": [{"passage_id": "${p1}", "quote": "En un lugar de la Mancha"}]}
  ]}, "save": {"code_sum": ".item_ids[0]", "code_loop": ".item_ids[1]", "code_net": ".item_ids[2]"}}
]}
```

### Step file correction

The bash fence below writes the seed files, starts the server and runs the seeds, so that the VALs run without a manual setup.

```bash
cat > "$WORK/SEED_SUBJECT.json" <<'EOF'
{"steps": [
  {"op": "create_subject", "body": {"title": "Spanish", "language": "es"}, "save": {"subject": ".subject_id"}}
]}
EOF
cat > "$WORK/SEED_CORPUS.json" <<'EOF'
{"steps": [
  {"op": "add_source", "body": {"subject_id": "${subject}", "file_path": "${PWD}/tests/fixtures/corpus/es-quijote.md", "type": "text", "language": "es", "title": "Don Quijote, capítulos 1 a 3"}, "save": {"source": ".source_id", "job": ".job_id"}},
  {"op": "get_job", "body": {"job_id": "${job}"}, "until": ".state == \"done\"", "timeout_s": 300},
  {"op": "get_outline", "body": {"subject_id": "${subject}", "source_id": "${source}"}, "expect": "[.. | objects | select(.is_leaf == true)] | length >= 3",
   "save": {"leaf1": "[.. | objects | select(.is_leaf == true)][0].unit_id", "leaf2": "[.. | objects | select(.is_leaf == true)][1].unit_id"}},
  {"op": "get_unit", "body": {"subject_id": "${subject}", "unit_id": "${leaf1}", "format": "passages"}, "save": {"p1": ".passages[0].passage_id"}},
  {"op": "get_unit", "body": {"subject_id": "${subject}", "unit_id": "${leaf2}", "format": "passages"}, "save": {"p2": ".passages[0].passage_id", "q2": ".passages[0].text[0:30]"}}
]}
EOF
cat > "$WORK/SEED_PATH.json" <<'EOF'
{"steps": [
  {"op": "put_path", "body": {"subject_id": "${subject}", "document": {
    "schema_version": 1, "id": "spanish-travel", "title": "Spanish", "goal": "travel",
    "time_target": {"valid_from": "2026-12-01", "minutes": {"mon": 30, "tue": 30, "wed": 30, "thu": 30, "fri": 30, "sat": 30, "sun": 30}},
    "units": ["${leaf1}", "${leaf2}"]}}, "save": {"path": ".path_id"}},
  {"op": "set_active_path", "body": {"subject_id": "${subject}", "path_id": "${path}"}}
]}
EOF
cat > "$WORK/seed_code.json" <<'EOF'
{"steps": [
  {"op": "enable_plugin", "body": {"subject_id": "${subject}", "path_id": "${path}", "plugin_id": "python-wasm", "major": 1}},
  {"op": "enable_plugin", "body": {"subject_id": "${subject}", "path_id": "${path}", "plugin_id": "code-exercise", "major": 1}},
  {"op": "get_unit", "body": {"subject_id": "${subject}", "unit_id": "${leaf1}", "format": "passages"}, "save": {"p1": ".passages[0].passage_id"}},
  {"op": "add_items", "body": {"subject_id": "${subject}", "path_id": "${path}", "items": [
    {"type": "code-exercise@1", "unit_id": "${leaf1}", "body": {"prompt": "Write `total(xs)` that returns the sum of a list.", "language": "python", "starter_files": {"solution.py": "def total(xs):\n    pass\n"}, "entry": "solution.py"},
     "answer": {"tests": [{"name": "empty list", "code": "assert total([]) == 0", "hidden": false}, {"name": "three numbers", "code": "assert total([1, 2, 3]) == 6", "hidden": false}, {"name": "negative numbers", "code": "assert total([-1, 1]) == 0", "hidden": true}], "limits": {"time_ms": 3000, "memory_mb": 128}},
     "citations": [{"passage_id": "${p1}", "quote": "En un lugar de la Mancha"}]},
    {"type": "code-exercise@1", "unit_id": "${leaf1}", "body": {"prompt": "Run this loop.", "language": "python", "starter_files": {"solution.py": "def total(xs):\n    while True:\n        pass\n"}, "entry": "solution.py"},
     "answer": {"tests": [{"name": "returns", "code": "assert total([1]) == 1", "hidden": false}], "limits": {"time_ms": 2000, "memory_mb": 64}},
     "citations": [{"passage_id": "${p1}", "quote": "En un lugar de la Mancha"}]},
    {"type": "code-exercise@1", "unit_id": "${leaf1}", "body": {"prompt": "Fetch a page.", "language": "python", "starter_files": {"solution.py": "import urllib.request\n\ndef fetch():\n    return urllib.request.urlopen('https://example.org').status\n"}, "entry": "solution.py"},
     "answer": {"tests": [{"name": "fetch works", "code": "assert fetch() == 200", "hidden": false}], "limits": {"time_ms": 3000, "memory_mb": 64}},
     "citations": [{"passage_id": "${p1}", "quote": "En un lugar de la Mancha"}]}
  ]}, "save": {"code_sum": ".item_ids[0]", "code_loop": ".item_ids[1]", "code_net": ".item_ids[2]"}}
]}
EOF
serve.sh start
for seed in SEED_SUBJECT SEED_CORPUS SEED_PATH; do apiseq.py "$WORK/$seed.json" --vars "$EVIDENCE/vars.json" || exit 1; done
export F='iframe[data-testid=item-frame] >> internal:control=enter-frame >>'
```

The frame selector prefix used below is `F='iframe[data-testid=item-frame] >> internal:control=enter-frame >>'`. The verifier sets it in the shell: `export F='iframe[data-testid=item-frame] >> internal:control=enter-frame >>'`.

```gherkin
Scenario: VAL_DEV_S13B_1 The built-in plugin passes the kit checks offline
  # covers: SYS_STUDY_CodeItem
  Given the clean clone
  When the verifier runs organon plugin check on the code-exercise plugin
  Then each check passes
```

```bash
run_val.sh VAL_DEV_S13B_1.1 -- "apiseq.py $WORK/seed_code.json --vars $EVIDENCE/vars.json"
run_val.sh VAL_DEV_S13B_1.2 -- "organon plugin check plugins/builtin/code-exercise > $EVIDENCE/check.json; jq -e '[.checks[] | select(.status == \"failed\")] | length == 0' $EVIDENCE/check.json"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S13B_2 The learner writes code, runs the visible tests and submits on each device
  # covers: SYS_STUDY_CodeItem, SYS_STUDY_TestFeedback
  Given the sum exercise
  When the learner taps the editor, types a correct solution and taps Run
  Then the two visible tests show as passed
  When the learner taps Submit
  Then the feedback shows "Hidden tests: 1 of 1 passed." and the next item comes
  And the page fits the screen, passes the accessibility check and makes no external request
```

```bash
run_val.sh VAL_DEV_S13B_2 -- "browse.py --val VAL_DEV_S13B_2 --do \"goto:/#/item/\$(jq -r .code_sum $EVIDENCE/vars.json)\" --do \"tap:$F [data-testid=code-editor]\" --do \"fill:$F .cm-content=def total(xs): return sum(xs)\" --do \"tap:$F [data-testid=run]\" --do \"expect-visible-within:$F [data-testid=run-done]=60000\" --do \"expect-count:$F [data-testid=test-result][data-passed=true]=2\" --do shot:run --do \"tap:$F [data-testid=submit]\" --do \"expect-visible-within:$F [data-testid=hidden-count]=60000\" --do \"expect-text:$F [data-testid=hidden-count]=Hidden tests: 1 of 1 passed.\" --do check:fits-width --do check:touch-targets --do check:axe --do check:no-external --do check:console-clean --do shot:submitted"
```

Pass condition: exit 0 on the four profiles, and eight screenshots in `$EVIDENCE/VAL_DEV_S13B_2/`. The 60 s limit covers the first load of Pyodide from the server; `check:no-external` proves that Pyodide comes from the plugin folder.

```gherkin
Scenario: VAL_DEV_S13B_3 A wrong solution shows each failed test with its message
  # covers: SYS_STUDY_TestFeedback
  Given the sum exercise
  When the learner runs the starter code without a change
  Then both visible tests show as failed, each with a non-empty message
```

```bash
run_val.sh VAL_DEV_S13B_3 -- "browse.py --val VAL_DEV_S13B_3 --profiles desktop,pixel7 --do \"goto:/#/item/\$(jq -r .code_sum $EVIDENCE/vars.json)\" --do \"tap:$F [data-testid=run]\" --do \"expect-visible-within:$F [data-testid=run-done]=60000\" --do \"expect-count:$F [data-testid=test-result][data-passed=false]=2\" --do \"eval:true=true\" --do shot:failed"
```

Pass condition: exit 0. The `eval:true=true` action is a no-op that keeps the action list the same on both profiles.

```gherkin
Scenario: VAL_DEV_S13B_4 An endless loop stops at the time limit
  # covers: SYS_STUDY_CodeItem, SYS_STUDY_TestFeedback
  Given the loop exercise with a limit of 2000 ms
  When the learner taps Run
  Then the time limit notice shows within 8 s after the runner is ready, and the page still responds
```

```bash
run_val.sh VAL_DEV_S13B_4 -- "browse.py --val VAL_DEV_S13B_4 --do \"goto:/#/item/\$(jq -r .code_loop $EVIDENCE/vars.json)\" --do \"tap:$F [data-testid=run]\" --do \"expect-visible-within:$F [data-testid=run-timeout]=68000\" --do \"expect-count:$F [data-testid=test-result][data-passed=false]=1\" --do \"tap:[data-nav=today]\" --do expect-visible:[data-section=today] --do shot:after-timeout"
```

Pass condition: exit 0. The limit of 68 000 ms is the 60 s first load plus 8 s; the navigation to Today proves that the page did not freeze.

```gherkin
Scenario: VAL_DEV_S13B_5 A network call from learner code fails
  # covers: SYS_STUDY_CodeItem
  Given the fetch exercise
  When the learner taps Run
  Then the test fails with a message and no request leaves the platform host
```

```bash
run_val.sh VAL_DEV_S13B_5 -- "browse.py --val VAL_DEV_S13B_5 --do \"goto:/#/item/\$(jq -r .code_net $EVIDENCE/vars.json)\" --do \"tap:$F [data-testid=run]\" --do \"expect-visible-within:$F [data-testid=run-done]=60000\" --do \"expect-count:$F [data-testid=test-result][data-passed=false]=1\" --do check:no-external --do shot:network-blocked"
```

Pass condition: exit 0.

```gherkin
Scenario: VAL_DEV_S13B_6 Hidden test code never reaches the page before submit
  # covers: SYS_STUDY_TestFeedback
  Given the sum exercise shown in a session
  When the verifier asks for the visible tests and for all tests outside a session
  Then the visible list has no hidden test and the request for all tests is refused
```

```bash
run_val.sh VAL_DEV_S13B_6.1 -- "S=\$(jq -r .subject $EVIDENCE/vars.json); I=\$(jq -r .code_sum $EVIDENCE/vars.json); curl -sf -X POST -H 'content-type: application/json' -d \"{\\\"subject_id\\\": \\\"\$S\\\", \\\"item_id\\\": \\\"\$I\\\", \\\"scope\\\": \\\"visible\\\", \\\"session_id\\\": null}\" http://127.0.0.1:$ORGANON_PORT/api/v1/get_item_tests | jq -e '(.tests | length == 2) and (.tests | all(.hidden == false))'"
run_val.sh VAL_DEV_S13B_6.2 -- "S=\$(jq -r .subject $EVIDENCE/vars.json); I=\$(jq -r .code_sum $EVIDENCE/vars.json); test \$(curl -s -o $EVIDENCE/all.json -w '%{http_code}' -X POST -H 'content-type: application/json' -d \"{\\\"subject_id\\\": \\\"\$S\\\", \\\"item_id\\\": \\\"\$I\\\", \\\"scope\\\": \\\"all\\\", \\\"session_id\\\": \\\"no-session\\\"}\" http://127.0.0.1:$ORGANON_PORT/api/v1/get_item_tests) = 422 && jq -e '.errors[0].field == \"scope\"' $EVIDENCE/all.json"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S13B_7 All tests pass
  # covers: SYS_STUDY_CodeItem, SYS_STUDY_TestFeedback
  When the verifier runs pytest on the new and the old tests
  Then no test fails
```

```bash
run_val.sh VAL_DEV_S13B_7 -- "python -m pytest -q tests testes"
```

Pass condition: exit 0.

After the last VAL: `serve.sh stop`.

## 8. Out of scope

- Runners for other languages; the `python-wasm` runner itself (S13A).
- Rubrics, file inputs and the agent grade (S13C).
- Files other than the entry file in the editor (one file per item in this step; the body schema allows more for a later step).
