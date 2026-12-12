# S14B: Steps, faded examples, Parsons, image regions and timed drills

Wave 9. Model class: low-budget implementer (plugins on finished recipes). Size: L. Slice: 14.

## 1. Goal

Add five built-in item types on the item-type contract: `steps@1` (ordered steps, a grade per step), worked examples with fading (a mode of `steps@1`), `parsons@1`, `image-regions@1` and `timed-drill@1`.
The grade of each step is stored with the input. A worked step whose solution the learner solved correctly 2 times shows without its solution in the next review. A drill stores the response time of each answer.

- System requirements delivered: `SYS_STUDY_StepItems`, `SYS_STUDY_FadedExamples`, `SYS_STUDY_ParsonsItem`, `SYS_STUDY_ImageRegionItem`, `SYS_STUDY_TimedDrill`.
- Acceptance scenarios moved forward: `VAL_STUDY_PracticeWithFeedback`.

## 2. Depends on

| Step | What it gives |
|---|---|
| S02E | The pattern of a built-in item type plugin; through S02B the recipes `steps`, `order`, `regions`, `choice` and `GradeResult.steps`; through S02C the frame host and the kit harness; through S02D `get_item_types` |
| S07B | Prepared sessions, `get_today`, `submit_input`, the `grade` table with `steps_json`, the `input` table with `content_json` and `seconds` |
| S07D | The item view `#/item/<item_id>` and Today, used by the browser VALs |

Note: S07D is a dependency of this step file. The roadmap table lists only S07B and S02E; the browser VALs need S07D, so this step starts after S07D merges.

## 3. Architecture slice

Components: `CMP_BuiltinItemTypes`, `CMP_GradeService`, `CMP_SessionBuilder`, `CMP_InputRecorder`.
Read first: [plugin-architecture.md §4.1](../../architecture/plugin-architecture.md#41-item-type), [learning-engine.md §4](../../architecture/learning-engine.md#4-grading), the [README §8.1 interface ledger](../README.md#81-interface-ledger).

All five plugins live in `plugins/builtin/<id>/`, version `1.0.0`, contract `item-type@1`, license `Apache-2.0`, `needs` `{"devices": [], "services": []}` unless the table says other, thresholds `{"fail_below": 0.5, "pass_at": 1.0}`, `self_rated` false.

### 3.1 `steps@1` and fading

| Schema | Content |
|---|---|
| Body | `{"prompt": string, "steps": [{"step_id": string, "prompt": string, "input_kind": "text" or "number" or "choice", "options"?: [string], "unit"?: string, "solution"?: string (Markdown; the worked solution)}] (1 to 12), "fading"?: {"after_correct": integer 1 to 5, default 2}}` |
| Answer | `{"steps": [{"step_id", "recipe": "text" or "numeric" or "choice" or "exact", "params"?: object, "answer": object, "weight"?: number > 0, default 1}]}` |
| Input | `{"steps": [{"step_id", "given": object}]}` |

- Grade: recipe `steps` of S02B: weighted mean of the step grades; each step uses its own recipe (`numeric` needs S14A; when it is not installed, `add_items` rejects the item with `schema_violation` on the step recipe). `GradeResult.steps` = `[{"step_id", "score", "feedback"}]`. The grade service stores it in `grade.steps_json` (`SYS_STUDY_StepItems`).
- Fading (`SYS_STUDY_FadedExamples`): a body with `fading` is a worked example. Each step shows its `solution` below its input. The pure function `organon/engine/fading.py::hidden_solutions(step_history: list[StepScore], after_correct: int) -> set[str]` gives the step ids whose count of stored step scores of 1.0 is at least `after_correct`. The step scores come from `grade.steps_json` of every input of the item, in each context (`review`, `test`, `pretest`, `practice`): a correct solution is a correct solution, and fading does not change the schedule or the progress scores.
- The session builder (S07B code, in `organon/engine/session_builder.py`) calls `hidden_solutions` for each `steps@1` item with `fading` and puts `"hidden_solutions": [step ids]` into the session item body. The view does not show the solution of those steps. `get_session` returns the same value.
- View: one block per step with its prompt, its input (`data-testid="step-<step_id>-input"`), its solution (`data-testid="step-<step_id>-solution"`, absent when hidden), and one "Submit" button (`data-testid="steps-submit"`). `show_feedback` shows the score of each step next to it.

### 3.2 `parsons@1`

| Schema | Content |
|---|---|
| Body | `{"prompt": string, "lines": [{"line_id": string, "text": string}] (2 to 30; the agent gives them in any order; distractors included), "indent": boolean (default true), "language"?: string}` |
| Answer | `{"order": [{"line_id", "indent": integer 0 to 8}], "distractors": [line_id]}` |
| Input | `{"order": [{"line_id", "indent": integer 0 to 8}]}` |

- Grade: recipe `order` of S02B with `indent` from the body (`SYS_STUDY_ParsonsItem`). A distractor in the input lowers the score as S02B defines.
- View: two lists, "Lines" and "Solution". Each line moves by drag, and by two buttons for touch: "Add" (`data-testid="parsons-add-<line_id>"`) and "Remove". Indent buttons "→" and "←" (`data-testid="parsons-indent-<line_id>"`, `parsons-outdent-<line_id>`). The view shows the lines in the order of the body after a stable shuffle by a hash of the item id, so the agent order gives no hint. Code text uses a monospace font and scrolls sideways in its box.

### 3.3 `image-regions@1`

| Schema | Content |
|---|---|
| Body | `{"prompt": string, "image": {"source_id": string, "file": string (path under the subject `files/`), "alt": string}, "labels": [string] (1 to 20)}` |
| Answer | `{"regions": [{"label": string, "box": [x0, y0, x1, y1] with each value 0 to 1, x0 < x1, y0 < y1}]}` |
| Input | `{"marks": [{"label": string, "x": number 0 to 1, "y": number 0 to 1}]}` |

- Grade: recipe `regions` of S02B: a mark is correct when it is inside a reference box of its label; score = correct marks ÷ reference regions; a second mark for the same label does not count (`SYS_STUDY_ImageRegionItem`). Feedback names each label: correct or wrong.
- The frame has no network. The host page reads the image from `/media/<subject_id>/<file>` and sends it in `init` as `body.image.data_url` (at most 4 MB; a larger image gives the frame `error` code `image_too_large`).
- View: the image fitted to the frame width; a label chooser (`data-testid="region-label"`); a tap or a click on the image puts a mark of the chosen label (`data-testid="region-image"`); each mark has a remove button of 44 pixels.
- `add_items` validates that `body.image.file` exists under the subject folder.

### 3.4 `timed-drill@1`

| Schema | Content |
|---|---|
| Body | `{"prompt": string, "categories": [string] (2 to 8), "stimuli": [{"stimulus_id": string, "text": string}] (3 to 50), "time_limit_ms": integer 500 to 30000}` |
| Answer | `{"labels": {stimulus_id: category}}` |
| Input | `{"responses": [{"stimulus_id": string, "category": string or null, "response_ms": integer >= 0}]}` |

- Grade: recipe `drill` (new, in `organon/engine/grade/drill.py`, added to `Recipe`): a response is correct when its category equals the label and `response_ms <= time_limit_ms`; score = correct ÷ stimuli. Feedback: correct count, the mean response time of the correct answers, and the stimuli that were wrong or too slow.
- Response times (`SYS_STUDY_TimedDrill`): the frame measures each response with `performance.now()` from the time the stimulus shows to the tap. The input content stores them; `get_input_history` returns them in `content.responses[].response_ms`.
- View: one stimulus at a time (`data-testid="drill-stimulus"`), one button per category (`data-testid="drill-cat-<n>"`, 0-based), a time bar. At the limit the stimulus counts as `category: null` and the next one shows. After the last stimulus, the frame sends `submit`.
- `needs.devices` = `[]`: a drill runs on the phone with touch.

### 3.5 Must not change

The recipes of S02B (only add `drill`), the contracts, the frame host, `submit_input` and `get_today` shapes, the other plugins, `tools/verify/`, `tests/fixtures/corpus/`, `pscpp/`, `testes/`.

## 4. Frameworks and libraries

No new package. Plain JavaScript modules in the frames (Pointer Events for drag and tap). Uses fsrs 6.3.4 through S07A, playwright 1.65.3 and jsonschema 4.26.0 through the kit.

## 5. Files to create or change

```text
organon/engine/fading.py
organon/engine/grade/drill.py
organon/engine/grade/recipes.py                add DRILL
organon/engine/session_builder.py              hidden_solutions for steps@1 items with fading
plugins/builtin/steps/  parsons/  image-regions/  timed-drill/
  plugin.json  schemas/{body,answer,input}.schema.json  frame/{index.html,main.js}  fixtures/grade/*.json  fixtures/bodies/*.json  README.md
tests/unit/engine/test_fading.py
tests/unit/grade/test_drill.py
tests/integration/test_steps_fading_session.py
tests/integration/test_structured_items_api.py
tests/fixtures/structured/drawing-regions.json  the regions of tests/fixtures/corpus/drawing.png
```

Grade fixtures per plugin, at least: steps (all correct 1.0; one of three wrong with equal weights 0.667; weights 1, 1, 2 with the last wrong 0.5); parsons (correct 1.0; wrong indent below 1.0; a distractor used below 1.0; two lines swapped below 1.0); image-regions (three of three 1.0; one mark outside 0.667; a duplicate label mark counted once); timed-drill (all correct in time 1.0; one correct but too slow 0.8 of 5; one `null` 0.8 of 5).

## 6. Tests to write first

| Test | Proves |
|---|---|
| `test_fading.py::test_hidden_after_two_correct` | Step scores `[1.0, 1.0]` for `s1` and `[1.0, 0.0]` for `s2` give `{"s1"}` |
| `test_fading.py::test_configured_count` | `after_correct = 3` keeps `s1` shown after two correct |
| `test_fading.py::test_all_contexts_count` | The caller query counts step scores of `pretest` and `review` inputs alike |
| `test_drill.py::test_slow_answer_is_wrong` | A right category after the limit is wrong |
| `test_drill.py::test_null_category_is_wrong` | A timeout is wrong |
| `test_steps_fading_session.py::test_solution_hidden_in_next_session` | Two correct reviews of step `s1`, then a prebuild, give `hidden_solutions == ["s1"]` |
| `test_steps_fading_session.py::test_step_scores_stored` | The grade row of a steps input has one `steps_json` entry per step |
| `test_structured_items_api.py::test_catalog_lists_five_types` | `get_item_types` lists `steps@1`, `parsons@1`, `image-regions@1`, `timed-drill@1` |
| `test_structured_items_api.py::test_drill_response_times_in_history` | `get_input_history` returns each `response_ms` |
| `test_structured_items_api.py::test_image_file_must_exist` | A missing image file gives `schema_violation` on `items[0].body.image.file` |

## 7. VALs

Setup: [protocol §3](../verification-protocol.md#3-setup-from-a-clean-clone) with `STEP=S14B`, `serve.sh start`, then the seeds SEED_SUBJECT, SEED_CORPUS and SEED_PATH of [protocol §7.3](../verification-protocol.md#73-seeds). Then this seed. It copies `drawing.png` into the raw corpus through `add_source`, so that the image file exists at `files/raw/<sha256>.png`. No ingestor reads PNG files, so the ingest job of that source ends `failed` with a typed error; the raw file stays, as S03A keeps the raw file before the ingest:

### Step file correction

The setup text above names the seeds but no block writes them, so the verification script starts with no server and no `vars.json`. The next block does this setup: it stops any server that an earlier step left running, starts the server, and writes and runs SEED_SUBJECT, SEED_CORPUS and SEED_PATH of [protocol §7.3](../verification-protocol.md#73-seeds). Every assertion below stays unchanged.

```bash
serve.sh stop
serve.sh start
cat > "$WORK/post.sh" <<'SH'
#!/usr/bin/env bash
set -euo pipefail
code=$(curl -s -o /tmp/post.$$ -w '%{http_code}' -X POST -H 'content-type: application/json' -d "$2" "http://127.0.0.1:$ORGANON_PORT/api/v1/$1")
cat /tmp/post.$$; rm -f /tmp/post.$$
test "$code" = 200
SH
chmod +x "$WORK/post.sh"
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
for s in SEED_SUBJECT SEED_CORPUS SEED_PATH; do apiseq.py "$WORK/$s.json" --vars "$EVIDENCE/vars.json"; done
```

The seed of this step follows.


```bash
cat > "$WORK/s14b-items.json" <<JSON
{"steps": [
  {"op": "add_source", "body": {"subject_id": "\${subject}", "file_path": "$PWD/tests/fixtures/corpus/drawing.png", "type": "text", "language": "es", "title": "Drawing"}, "expect_status": 200, "save": {"img_source": ".source_id"}},
  {"op": "list_sources", "body": {"subject_id": "\${subject}"}, "save": {"img_sha": "[.sources[] | select(.title == \"Drawing\")][0].sha256"}},
  {"op": "add_items", "body": {"subject_id": "\${subject}", "path_id": "\${path}", "items": [
    {"type": "steps@1", "unit_id": "\${leaf1}", "body": {"prompt": "Lea y responda", "fading": {"after_correct": 2}, "steps": [
      {"step_id": "s1", "prompt": "Primera palabra de la frase", "input_kind": "text", "solution": "En"},
      {"step_id": "s2", "prompt": "Región de la frase", "input_kind": "text", "solution": "la Mancha"}]},
     "answer": {"steps": [{"step_id": "s1", "recipe": "text", "answer": {"accepted": ["En"]}}, {"step_id": "s2", "recipe": "text", "answer": {"accepted": ["la Mancha", "Mancha"]}}]},
     "citations": [{"passage_id": "\${p1}", "quote": "En un lugar de la Mancha"}]},
    {"type": "parsons@1", "unit_id": "\${leaf1}", "body": {"prompt": "Ordene la frase", "indent": false, "lines": [{"line_id": "a", "text": "de la Mancha"}, {"line_id": "b", "text": "En un lugar"}, {"line_id": "x", "text": "de la Castilla"}]},
     "answer": {"order": [{"line_id": "b", "indent": 0}, {"line_id": "a", "indent": 0}], "distractors": ["x"]},
     "citations": [{"passage_id": "\${p1}", "quote": "En un lugar de la Mancha"}]},
    {"type": "image-regions@1", "unit_id": "\${leaf1}", "body": {"prompt": "Marque la primera caja", "labels": ["caja 1"], "image": {"source_id": "\${img_source}", "file": "raw/\${img_sha}.png", "alt": "Tres cajas y dos flechas"}},
     "answer": {"regions": [{"label": "caja 1", "box": [0.0, 0.0, 0.4, 1.0]}]},
     "citations": [{"passage_id": "\${p1}", "quote": "En un lugar de la Mancha"}]},
    {"type": "timed-drill@1", "unit_id": "\${leaf1}", "body": {"prompt": "¿Lugar o persona?", "categories": ["lugar", "persona"], "time_limit_ms": 4000, "stimuli": [{"stimulus_id": "m", "text": "la Mancha"}, {"stimulus_id": "h", "text": "un hidalgo"}, {"stimulus_id": "l", "text": "un lugar"}]},
     "answer": {"labels": {"m": "lugar", "h": "persona", "l": "lugar"}},
     "citations": [{"passage_id": "\${p1}", "quote": "no ha mucho tiempo que vivía un hidalgo"}]}
  ]}, "save": {"steps_item": ".item_ids[0]", "parsons_item": ".item_ids[1]", "regions_item": ".item_ids[2]", "drill_item": ".item_ids[3]"}},
  {"op": "_test/clock", "body": {"now": "2026-12-07T08:00:00-03:00"}},
  {"op": "_test/prebuild", "body": {"subject_id": "\${subject}", "path_id": "\${path}"}},
  {"op": "get_today", "body": {"subject_id": "\${subject}", "device": "computer"}, "save": {"session": ".session_id"}}
]}
JSON
apiseq.py "$WORK/s14b-items.json" --vars "$EVIDENCE/vars.json"
```

Helper used below (submit one input with the context that the session gives):

```bash
submit() { # $1 item var, $2 content JSON, $3 save name
  local S=$(jq -r .subject $EVIDENCE/vars.json) SID=$(jq -r .session $EVIDENCE/vars.json) I=$(jq -r ".$1" $EVIDENCE/vars.json)
  local CTX=$(curl -sf -X POST -H 'content-type: application/json' -d "{\"subject_id\":\"$S\",\"session_id\":\"$SID\"}" http://127.0.0.1:$ORGANON_PORT/api/v1/get_session | jq -r --arg i "$I" '[.items[] | select(.item_id == $i)][0].context // "review"')
  curl -sf -X POST -H 'content-type: application/json' -d "{\"subject_id\":\"$S\",\"session_id\":\"$SID\",\"item_id\":\"$I\",\"context\":\"$CTX\",\"content\":$2,\"started_at\":\"2026-12-07T08:01:00-03:00\",\"seconds\":12}" http://127.0.0.1:$ORGANON_PORT/api/v1/submit_input > "$EVIDENCE/$3.json"
}
export -f submit
```

`run_val.sh` runs each command in a new `bash`, so the helper is exported with `export -f`.

```gherkin
Scenario: VAL_DEV_S14B_1 A steps item stores the score of each step
  # covers: SYS_STUDY_StepItems
  Given the steps item in the session
  When the learner answers step s1 correctly and step s2 wrongly
  Then the grade has score 0.5 and the history shows one score per step
```

```bash
run_val.sh VAL_DEV_S14B_1.1 -- "submit steps_item '{\"steps\":[{\"step_id\":\"s1\",\"given\":{\"text\":\"En\"}},{\"step_id\":\"s2\",\"given\":{\"text\":\"Castilla\"}}]}' steps1 && jq -e '(.grade.score - 0.5 | fabs) < 0.001' $EVIDENCE/steps1.json"
run_val.sh VAL_DEV_S14B_1.2 -- "curl -sf -X POST -H 'content-type: application/json' -d \"{\\\"subject_id\\\":\\\"$(jq -r .subject $EVIDENCE/vars.json)\\\",\\\"item_id\\\":\\\"$(jq -r .steps_item $EVIDENCE/vars.json)\\\"}\" http://127.0.0.1:$ORGANON_PORT/api/v1/get_input_history | jq -e '.inputs[-1].grades[0] | (.steps | length == 2) and ([.steps[] | select(.step_id == \"s1\") | .score] == [1]) and ([.steps[] | select(.step_id == \"s2\") | .score] == [0])'"
```

Pass condition: both commands exit 0. `get_input_history` returns `steps` in each grade entry (the grade field of S09A carries `steps_json` as `steps`).

```gherkin
Scenario: VAL_DEV_S14B_2 A worked step solved correctly two times is hidden in the next review
  # covers: SYS_STUDY_FadedExamples
  Given the steps item with fading after 2 correct answers and one correct answer of s1 already stored
  When the learner solves s1 correctly in a second review and the session is built again
  Then the next session hides the solution of s1 and still shows the solution of s2
```

```bash
cat > "$WORK/s14b-day2.json" <<'JSON'
{"steps": [
  {"op": "_test/clock", "body": {"now": "2026-12-20T08:00:00-03:00"}},
  {"op": "_test/prebuild", "body": {"subject_id": "${subject}", "path_id": "${path}"}},
  {"op": "get_today", "body": {"subject_id": "${subject}", "device": "computer"}, "save": {"session": ".session_id"}}
]}
JSON
cat > "$WORK/s14b-day3.json" <<'JSON'
{"steps": [
  {"op": "_test/clock", "body": {"now": "2027-01-20T08:00:00-03:00"}},
  {"op": "_test/prebuild", "body": {"subject_id": "${subject}", "path_id": "${path}"}},
  {"op": "get_today", "body": {"subject_id": "${subject}", "device": "computer"}, "save": {"session": ".session_id"},
   "expect": "[.items[] | select(.item_id == \"${steps_item}\") | .body.hidden_solutions] == [[\"s1\"]]"}
]}
JSON
run_val.sh VAL_DEV_S14B_2.1 -- "apiseq.py $WORK/s14b-day2.json --vars $EVIDENCE/vars.json && submit steps_item '{\"steps\":[{\"step_id\":\"s1\",\"given\":{\"text\":\"En\"}},{\"step_id\":\"s2\",\"given\":{\"text\":\"Castilla\"}}]}' steps2"
run_val.sh VAL_DEV_S14B_2.2 -- "apiseq.py $WORK/s14b-day3.json --vars $EVIDENCE/vars.json"
run_val.sh VAL_DEV_S14B_2.3 -- "browse.py --val VAL_DEV_S14B_2 --do \"goto:/#/item/$(jq -r .steps_item $EVIDENCE/vars.json)\" --do 'frame:iframe' --do 'expect-hidden:[data-testid=step-s1-solution]' --do 'expect-visible:[data-testid=step-s2-solution]' --do 'tap:[data-testid=step-s1-input]' --do 'frame:main' --do check:fits-width --do check:touch-targets --do check:axe --do check:no-external --do check:console-clean --do shot:faded"
```

Pass condition: each command exits 0. The first correct s1 is the submit of VAL_DEV_S14B_1; the second is the submit of command 1.

```gherkin
Scenario: VAL_DEV_S14B_3 A Parsons item takes order and leaves out distractors, also with touch
  # covers: SYS_STUDY_ParsonsItem
  Given the Parsons item
  When the learner adds "En un lugar" and then "de la Mancha" with taps and submits
  Then the score is 1.0; and an input with the distractor gets a score below 1.0
```

```bash
run_val.sh VAL_DEV_S14B_3.1 -- "browse.py --val VAL_DEV_S14B_3 --do \"goto:/#/item/$(jq -r .parsons_item $EVIDENCE/vars.json)\" --do 'frame:iframe' --do 'tap:[data-testid=parsons-add-b]' --do 'tap:[data-testid=parsons-add-a]' --do 'eval:document.querySelectorAll(\"[data-testid^=parsons-solution-line]\").length=2' --do 'frame:main' --do check:fits-width --do check:touch-targets --do check:axe --do check:no-external --do check:console-clean --do shot:parsons"
run_val.sh VAL_DEV_S14B_3.2 -- "submit parsons_item '{\"order\":[{\"line_id\":\"b\",\"indent\":0},{\"line_id\":\"a\",\"indent\":0}]}' parsons_ok && jq -e '.grade.score == 1' $EVIDENCE/parsons_ok.json"
run_val.sh VAL_DEV_S14B_3.3 -- "submit parsons_item '{\"order\":[{\"line_id\":\"b\",\"indent\":0},{\"line_id\":\"x\",\"indent\":0}]}' parsons_bad && jq -e '.grade.score < 1' $EVIDENCE/parsons_bad.json"
```

Pass condition: each command exits 0. Each solution line in the view has `data-testid="parsons-solution-line-<line_id>"`.

```gherkin
Scenario: VAL_DEV_S14B_4 Image region marks are graded against the reference regions
  # covers: SYS_STUDY_ImageRegionItem
  Given the image-regions item with one reference box on the left of the drawing
  When the learner marks inside the box, and later outside it
  Then the first score is 1.0 and the second is 0.0, and the view works with touch on each profile
```

```bash
run_val.sh VAL_DEV_S14B_4.1 -- "submit regions_item '{\"marks\":[{\"label\":\"caja 1\",\"x\":0.2,\"y\":0.5}]}' reg_ok && jq -e '.grade.score == 1' $EVIDENCE/reg_ok.json"
run_val.sh VAL_DEV_S14B_4.2 -- "submit regions_item '{\"marks\":[{\"label\":\"caja 1\",\"x\":0.8,\"y\":0.5}]}' reg_bad && jq -e '.grade.score == 0' $EVIDENCE/reg_bad.json"
run_val.sh VAL_DEV_S14B_4.3 -- "browse.py --val VAL_DEV_S14B_4 --do \"goto:/#/item/$(jq -r .regions_item $EVIDENCE/vars.json)\" --do 'frame:iframe' --do 'expect-visible:[data-testid=region-image]' --do 'tap:[data-testid=region-image]' --do 'expect-count:[data-testid^=region-mark]=1' --do 'frame:main' --do check:fits-width --do check:touch-targets --do check:axe --do check:no-external --do check:console-clean --do shot:regions"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S14B_5 A timed drill stores the response time of each answer
  # covers: SYS_STUDY_TimedDrill
  Given the drill item with a limit of 4000 ms
  When the learner answers the three stimuli in the browser on each profile
  Then the history of the drill has three responses, each with a response time from 0 to 4000 ms
```

```bash
for prof in desktop phone360 pixel7 iphone14; do
  run_val.sh VAL_DEV_S14B_5.$prof -- "browse.py --val VAL_DEV_S14B_5 --profiles $prof --do \"goto:/#/item/$(jq -r .drill_item $EVIDENCE/vars.json)\" --do 'frame:iframe' --do 'tap:[data-testid=drill-cat-0]' --do 'tap:[data-testid=drill-cat-1]' --do 'tap:[data-testid=drill-cat-0]' --do 'frame:main' --do 'expect-visible:[data-testid=feedback]' --do check:fits-width --do check:touch-targets --do check:axe --do check:no-external --do check:console-clean --do shot:drill"
done
run_val.sh VAL_DEV_S14B_5.history -- "curl -sf -X POST -H 'content-type: application/json' -d \"{\\\"subject_id\\\":\\\"$(jq -r .subject $EVIDENCE/vars.json)\\\",\\\"item_id\\\":\\\"$(jq -r .drill_item $EVIDENCE/vars.json)\\\"}\" http://127.0.0.1:$ORGANON_PORT/api/v1/get_input_history | jq -e '(.inputs | length >= 4) and (.inputs | all(.content.responses | length == 3 and all(.response_ms >= 0 and .response_ms <= 4000)))'"
```

Pass condition: each command exits 0. The feedback panel of the item view has `data-testid="feedback"` (S07D).

```gherkin
Scenario: VAL_DEV_S14B_6 The plugins pass the kit checks and the tests pass
  # covers: SYS_STUDY_StepItems, SYS_STUDY_FadedExamples, SYS_STUDY_ParsonsItem, SYS_STUDY_ImageRegionItem, SYS_STUDY_TimedDrill
  Given the clean clone
  When the verifier runs organon plugin check on the four plugins and pytest
  Then every check passes and no test fails
```

```bash
for p in steps parsons image-regions timed-drill; do
  run_val.sh VAL_DEV_S14B_6.$p -- "organon plugin check plugins/builtin/$p > $EVIDENCE/check-$p.json; jq -e '.checks | all(.status == \"passed\")' $EVIDENCE/check-$p.json"
done
run_val.sh VAL_DEV_S14B_6.pytest -- "python -m pytest -q tests testes"
```

Pass condition: each command exits 0.

After the last VAL: `serve.sh stop`.

## 8. Out of scope

- Template variants and skill groups (S14C).
- Steps with a code runner or a tool (later item types can reuse `steps@1` recipes).
- Polygons for image regions; this step has boxes only.
