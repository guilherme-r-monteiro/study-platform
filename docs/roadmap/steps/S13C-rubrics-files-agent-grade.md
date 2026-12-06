# S13C: File inputs, rubrics, self-grade, review queue and agent grade

Wave 11. Model class: low-budget implementer (rows, one upload and two views). Size: L. Slice: 13.

## 1. Goal

Let the learner give a photo, a drawing, a file, a video, an audio recording or a MIDI file as the input of an item; grade open work with a rubric that the learner rates at once; let the agent read the rubric inputs without an agent grade and write an agent grade later; show the self-grade and the agent grade side by side, and a media input next to the reference or an earlier attempt.

- System requirements delivered: `SYS_STUDY_FileInput`, `SYS_STUDY_MediaCompare`, `SYS_STUDY_Rubric`, `SYS_STUDY_SelfGradeAtOnce`, `SYS_STUDY_AgentGrade`, `SYS_STUDY_ReviewQueue`.
- Acceptance scenario that passes end to end after this step (with S13B): `VAL_STUDY_PracticeWithFeedback`.

## 2. Depends on

| Step | What it gives |
|---|---|
| S09C | The input views: the recorder (`MediaRecorder`) of Record recall, the History view `#/history/item/<item_id>` with two chosen attempts side by side, the flag control |
| S12A | `get_learner_record` (review states for the VALs), `AGENT_GUIDE.md` and its contract test |
| S13B | `code-exercise@1`, used by VAL_DEV_S13C_1 for the code part of `VAL_STUDY_PracticeWithFeedback` |
| S07D (through S09C) | The item view, `#/item/<item_id>` in a `practice` session, the feedback in place, the next-item control `data-testid="next-item"` |
| S07B, S02B (through S09C) | `submit_input`, the `grade` table, the `rubric` recipe and `score_to_rating` |

## 3. Architecture slice

Components: `CMP_InputRecorder`, `CMP_GradeService`, `CMP_Records`, `CMP_InputViews`, `CMP_TrackingViews`, `CMP_BuiltinItemTypes` ([learning-engine.md §4](../../architecture/learning-engine.md), [agent-api.md §2.6 and §2.7](../../architecture/agent-api.md), [decision 0010](../../decisions/0010-optional-later-agent-grade.md)).

```mermaid
flowchart TB
    pick[Learner: photo, drawing, file, video, audio or MIDI in the host page] --> up[upload_input_file: file row, file in files/inputs]
    up --> frame[rubric-task frame: level per criterion]
    frame --> submit[submit_input: files and levels]
    submit --> self[rubric recipe: self-grade score, rating, schedule at once]
    self --> next[Feedback and the next item at once]
    submit --> queue[get_review_queue: rubric inputs without an agent grade]
    queue --> agent[Agent, later: put_agent_grade]
    agent --> hist[History: self-grade and agent grade side by side; media next to the reference]
```

### 3.1 Operations

| Operation | Who | Writes | Input | Output |
|---|---|---|---|---|
| `upload_input_file` | W | yes | `multipart/form-data` at `POST /api/v1/upload_input_file`: fields `subject_id`, `item_id`, `file` | `{"file_id", "media_type", "bytes", "sha256", "url"}` |
| `get_review_queue` | A | no | `{"subject_id", "path_id", "limit": 50, "cursor": null}` | `{"inputs": [{"input_id", "item_id", "unit_id", "at", "content", "files": [{"file_id", "media_type", "bytes", "url"}], "rubric": <rubric of the item>, "self_grade": {"score", "rating", "criteria": [{"criterion_id", "level", "score"}]}}], "next_cursor"}` |
| `put_agent_grade` | A | yes | `{"subject_id", "input_id", "levels": {"<criterion_id>": <level index>}, "comment": Markdown string (0 to 4000 chars)}` | `{"grade_id", "score"}` |

Rules:

- `upload_input_file` is the one operation with a multipart body. The registry of S01A lists it in the OpenAPI description with a `multipart/form-data` request schema. It stores the file at `files/inputs/<file_id>.<ext>` and one `input_file` row with `input_id = NULL` until `submit_input` links it. Accepted media types: `image/png`, `image/jpeg`, `image/webp`, `audio/wav`, `audio/webm`, `audio/mp4`, `audio/mpeg`, `audio/midi`, `video/mp4`, `video/webm`, `application/pdf`. The type comes from the first bytes of the file (a fixed table of signatures in `organon/engine/file_types.py`), not from the name. Another type gives 422 `unsupported_media_type`; more than 200 MB gives 422 `file_too_large`. `url` is `/media/<subject_id>/files/inputs/<file_id>.<ext>`.
- `submit_input` (S07B) takes `content.files: [file_id]` for any item type whose manifest has `kind_fields.accepts_files`. It links each file to the input; an unknown or already linked `file_id` gives 422 `schema_violation` with `field` `content.files[i]`.
- `get_review_queue` returns the inputs of the path whose item has a rubric, that have a `self` grade and no `agent` grade, oldest first.
- `put_agent_grade` writes one `grade` row with `grader = 'agent'`, `criteria_json` and `comment`. It computes the score with the `rubric` recipe. It does not change `item_schedule` ([learning-engine.md §2](../../architecture/learning-engine.md), rubric rule). A second agent grade for the same input gives 409 `duplicate`. An input without a rubric, or a level index outside the levels of a criterion, gives 422 `schema_violation` with the `field` of the level. Unknown input: 404 `unknown_input`.
- `put_agent_grade` and `get_review_queue` are agent operations: S08A refuses `put_agent_grade` through the private network.

### 3.2 Rubric and the `rubric-task@1` item type

The rubric is the `rubric` field of `add_items` (S06B), stored in `item.rubric_json`:

```json
{"criteria": [
  {"id": "layout", "title": "Layout", "weight": 2, "levels": [{"score": 0, "description": "Boxes overlap"}, {"score": 0.5, "description": "Some boxes overlap"}, {"score": 1, "description": "Clear layout"}]},
  {"id": "labels", "title": "Labels", "weight": 1, "levels": [{"score": 0, "description": "No labels"}, {"score": 1, "description": "Each box has a label"}]}
]}
```

Schema: 1 to 10 criteria; `weight` > 0; 2 to 6 levels, each `score` from 0 to 1, in ascending order.
Self-grade: `score = Σ weight × level score / Σ weight` (the `rubric` recipe of S02B); the rating comes from `score_to_rating` with the thresholds of the item type, and the scheduler updates at once in the same request (`SYS_STUDY_SelfGradeAtOnce`).

Built-in plugin `plugins/builtin/rubric-task/` (built with `organon plugin new --kind item-type`; no worker, so no confirmation):

| Part | Content |
|---|---|
| Body schema | `{"prompt": Markdown, "accepts": ["photo", "drawing", "file", "video", "audio", "midi"] (1 or more), "reference": {"markdown": string or null, "media": {"kind": "image" or "audio" or "video", "url": string} or null}}` |
| Answer schema | `{}` (the reference is in the body and shows only after submit, in `show_feedback`) |
| Input schema | `{"levels": {"<criterion_id>": integer}, "files": [string]}` |
| `kind_fields` | `{"grade": {"recipe": "rubric"}, "thresholds": {"fail_below": 0.5, "pass_at": 0.9}, "self_rated": true, "accepts_files": true}` |
| View | Shows the prompt; after the host reports one or more uploaded files (`files_ready` message, host to frame, with the file ids), shows each criterion with one radio group of its levels; a "Submit" button is active when each criterion has a level |

### 3.3 Host file controls (input views)

`organon/web/static/js/inputs/file-input.js` exports `mountFileControls(container, {accepts, subjectId, itemId, onReady})`. For an item whose type has `accepts_files`, the item view of S07D mounts it below the frame. It shows one control per accepted kind:

| Kind | Control | Test id |
|---|---|---|
| `photo` | `<input type="file" accept="image/*" capture="environment">` | `file-photo` |
| `drawing` | A canvas with pen, eraser and clear; "Use drawing" exports PNG with `canvas.toBlob` | `file-drawing`, `drawing-use` |
| `file` | `<input type="file">` | `file-any` |
| `video` | Record with `MediaRecorder` (camera and microphone), or pick a file with `accept="video/*" capture` | `file-video` |
| `audio` | The recorder of S09C (buttons `record-start` and `record-stop`), or a file with `accept="audio/*"` | `file-audio`, `record-start`, `record-stop` |
| `midi` | A file with `accept=".mid,.midi,audio/midi"`; where the browser has Web MIDI, a "Record MIDI" button that records note events into a standard MIDI file | `file-midi` |

Each control uploads at once and lists the uploaded file with a preview (`data-testid="uploaded-file"`). The host sends `files_ready` to the frame and adds `files` to the input on submit. When the item type has `kind_fields.host_submit: true` (a frame without its own Submit button), the host shows a Submit button `data-testid="submit-input"`, active after the first upload, which sends `{"files": [...]}` as the input.

### 3.4 Views of grades and media

| View | Change | Test ids |
|---|---|---|
| Feedback after submit (S07D) | Shows the self-grade score in percent and the level of each criterion, then the reference (Markdown and media) next to the uploaded media: two columns at 600 CSS pixels and wider, one above the other below | `grade-self`, `reference`, `input-media` |
| Uploaded file | After an upload, the name and the size of each file show in a list under its control, before the submit; the host Submit button is `item-submit` (S09C) | `uploaded-file`, `item-submit` |
| History (S09C), `#/history/item/<item_id>` | Each attempt shows its files as media (image, audio or video player); the two chosen attempts show side by side; each attempt shows the self-grade and, when it exists, the agent grade with its levels and comment, in two columns | `history-entry`, `input-media`, `grade-self`, `grade-agent` |

### 3.5 Tables

No new table. `input_file` and `grade` exist since S07B ([data-model.md §2.3](../../architecture/data-model.md)). Migration `1320_input_file_unlinked.sql` (next free number): make `input_file.input_id` nullable and add `sha256 TEXT`, `uploaded_at TEXT`; add a partial unique index `grade(input_id) WHERE grader = 'agent'`.

### 3.6 Must not change

The scheduler (S07A); the rule that an agent grade never changes a schedule; the existing grades of other item types; `AGENT_GUIDE.md` except the "Continue later" note and the two new lines `` - `get_review_queue` `` and `` - `put_agent_grade` `` in "Operations used"; `tools/verify/`; `tests/fixtures/corpus/`; the existing installation.

## 4. Frameworks and libraries

fastapi 0.165.1 and python-multipart 0.0.34 (multipart upload), pydantic 2.14.4; browser APIs `MediaRecorder`, `canvas.toBlob`, Web MIDI (where present); playwright 1.65.3 and pytest 9.2.0 for tests. No new package.

## 5. Files to create or change

```text
plugins/builtin/rubric-task/  plugin.json  README.md  schemas/*.schema.json  frame/index.html  frame/main.js  fixtures/...
organon/engine/file_types.py
organon/ops/input_files.py              upload_input_file
organon/ops/review_queue.py             get_review_queue, put_agent_grade
organon/engine/recorder.py              link content.files to the input
organon/store/migrations/1320_input_file_unlinked.sql
organon/web/static/js/inputs/file-input.js
organon/web/static/js/inputs/drawing.js
organon/web/static/js/sections/item.js          mount the file controls; feedback with grade-self and reference
organon/web/static/js/sections/history.js       media, grade-self and grade-agent columns
AGENT_GUIDE.md                                  two lines in "Operations used"
tests/unit/engine/test_file_types.py
tests/integration/test_input_files.py  test_review_queue.py
tests/e2e/test_rubric_task.py  test_history_grades.py
```

## 6. Tests to write first

| Test | Proves |
|---|---|
| `test_file_types.py::test_signature_wins_over_name` | A PNG named `photo.mp4` gives `image/png` |
| `test_file_types.py::test_unknown_type_is_rejected` | A text file gives `unsupported_media_type` |
| `test_input_files.py::test_upload_stores_file_and_hash` | The stored bytes have the returned SHA-256 |
| `test_input_files.py::test_submit_links_files` | After `submit_input` the `input_file` row has the input id; a second link gives 422 |
| `test_review_queue.py::test_rubric_score_is_weighted_mean` | Levels `layout=1` (0.5) and `labels=1` (1) with weights 2 and 1 give 0.667 |
| `test_review_queue.py::test_self_grade_updates_schedule_in_request` | `item_schedule.reps` is 1 after the response |
| `test_review_queue.py::test_queue_lists_only_without_agent_grade` | Before the agent grade the input is listed; after it, not |
| `test_review_queue.py::test_agent_grade_does_not_change_schedule` | `item_schedule` is equal before and after `put_agent_grade` |
| `test_review_queue.py::test_second_agent_grade_is_duplicate` | 409 `duplicate` |
| `test_rubric_task.py::test_submit_needs_a_file_and_each_level` | The Submit button is disabled until one file and each level are set |
| `test_history_grades.py::test_self_and_agent_grade_side_by_side` | Both grade blocks show in one attempt |

## 7. VALs

Setup: [protocol §3](../verification-protocol.md#3-setup-from-a-clean-clone) with `STEP=S13C`, then `serve.sh start`.
Run SEED_SUBJECT, SEED_CORPUS and SEED_PATH of [protocol §7.3](../verification-protocol.md#73-seeds) with `--vars $EVIDENCE/vars.json`, then the seed `seed_code.json` of [S13B §7](S13B-code-exercise.md#7-vals) (same text), then this seed (`$WORK/seed_rubric.json`):

```json
{"steps": [
  {"op": "enable_plugin", "body": {"subject_id": "${subject}", "path_id": "${path}", "plugin_id": "rubric-task", "major": 1}},
  {"op": "add_items", "body": {"subject_id": "${subject}", "path_id": "${path}", "items": [
    {"type": "rubric-task@1", "unit_id": "${leaf1}",
     "body": {"prompt": "Draw the places of the first paragraph as boxes with arrows, then take a photo.", "accepts": ["photo", "drawing", "file", "video", "audio", "midi"],
              "reference": {"markdown": "Three boxes: **la Mancha**, the house, the hidalgo.", "media": null}},
     "answer": {},
     "rubric": {"criteria": [
       {"id": "layout", "title": "Layout", "weight": 2, "levels": [{"score": 0, "description": "Boxes overlap"}, {"score": 0.5, "description": "Some boxes overlap"}, {"score": 1, "description": "Clear layout"}]},
       {"id": "labels", "title": "Labels", "weight": 1, "levels": [{"score": 0, "description": "No labels"}, {"score": 1, "description": "Each box has a label"}]}]},
     "citations": [{"passage_id": "${p1}", "quote": "En un lugar de la Mancha"}]}
  ]}, "save": {"rubric_item": ".item_ids[0]"}}
]}
```

Then set the frame prefix: `export F='iframe[data-testid=item-frame] >> internal:control=enter-frame >>'`.

```gherkin
Scenario: VAL_DEV_S13C_1 The code part of the practice scenario runs with the agent disconnected
  # covers: SYS_STUDY_SelfGradeAtOnce
  Given a programming item and no agent process on the host
  When the learner submits a correct solution in the browser
  Then the result of each test shows at once
```

```bash
run_val.sh VAL_DEV_S13C_1.1 -- "apiseq.py $WORK/seed_code.json --vars $EVIDENCE/vars.json && apiseq.py $WORK/seed_rubric.json --vars $EVIDENCE/vars.json"
run_val.sh VAL_DEV_S13C_1.2 -- "browse.py --val VAL_DEV_S13C_1 --profiles desktop,pixel7 --do \"goto:/#/item/\$(jq -r .code_sum $EVIDENCE/vars.json)\" --do \"tap:$F [data-testid=code-editor]\" --do \"fill:$F .cm-content=def total(xs): return sum(xs)\" --do \"tap:$F [data-testid=submit]\" --do \"expect-visible-within:$F [data-testid=hidden-count]=60000\" --do \"expect-count:$F [data-testid=test-result][data-passed=true]=2\" --do shot:code"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S13C_2 Each file kind uploads and is stored with its type and hash
  # covers: SYS_STUDY_FileInput
  Given the rubric item
  When the verifier uploads a PNG, an MP4, a WAV and a MIDI file, and a text file
  Then the four media files are stored with the media types image/png, video/mp4, audio/wav and audio/midi and their SHA-256
  And the text file is refused with unsupported_media_type
```

```bash
python -c "import struct,sys; open(sys.argv[1],'wb').write(b'MThd'+struct.pack('>IHHH',6,0,1,96)+b'MTrk'+struct.pack('>I',12)+bytes([0,0x90,60,64,96,0x80,60,64,0,0xFF,0x2F,0]))" "$WORK/note.mid"
run_val.sh VAL_DEV_S13C_2.1 -- "S=\$(jq -r .subject $EVIDENCE/vars.json); I=\$(jq -r .rubric_item $EVIDENCE/vars.json); for f in tests/fixtures/corpus/drawing.png:image/png tests/fixtures/corpus/es-quijote-20s.mp4:video/mp4 tests/fixtures/corpus/es-recall-6s.wav:audio/wav $WORK/note.mid:audio/midi; do p=\${f%%:*}; t=\${f##*:}; curl -sf -F subject_id=\$S -F item_id=\$I -F file=@\$p http://127.0.0.1:$ORGANON_PORT/api/v1/upload_input_file > $EVIDENCE/up.json || exit 1; jq -e --arg t \$t --arg h \$(sha256sum \$p | cut -c1-64) '.media_type == \$t and .sha256 == \$h' $EVIDENCE/up.json || exit 1; curl -sf http://127.0.0.1:$ORGANON_PORT\$(jq -r .url $EVIDENCE/up.json) | sha256sum | grep -q \$(sha256sum \$p | cut -c1-64) || exit 1; done"
run_val.sh VAL_DEV_S13C_2.2 -- "S=\$(jq -r .subject $EVIDENCE/vars.json); I=\$(jq -r .rubric_item $EVIDENCE/vars.json); test \$(curl -s -o $EVIDENCE/bad.json -w '%{http_code}' -F subject_id=\$S -F item_id=\$I -F file=@tests/fixtures/corpus/es-quijote.md http://127.0.0.1:$ORGANON_PORT/api/v1/upload_input_file) = 422 && jq -e '.errors[0].code == \"unsupported_media_type\"' $EVIDENCE/bad.json"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S13C_3 The learner adds a photo, rates each criterion, and sees the self-grade and the next control at once
  # covers: SYS_STUDY_FileInput, SYS_STUDY_Rubric, SYS_STUDY_SelfGradeAtOnce, SYS_STUDY_MediaCompare
  Given the rubric item and no agent process on the host
  When the learner picks the photo drawing.png and taps the levels "Some boxes overlap" and "Each box has a label"
  And the learner taps Submit
  Then the self-grade 67% shows at once with the reference next to the photo, and the next-item control shows
```

```bash
run_val.sh VAL_DEV_S13C_3 -- "browse.py --val VAL_DEV_S13C_3 --do \"goto:/#/item/\$(jq -r .rubric_item $EVIDENCE/vars.json)\" --do upload:[data-testid=file-photo]=tests/fixtures/corpus/drawing.png --do expect-visible:[data-testid=uploaded-file] --do \"tap:$F text=Some boxes overlap\" --do \"tap:$F text=Each box has a label\" --do shot:before-submit --do \"tap:$F [data-testid=submit]\" --do expect-visible:[data-testid=grade-self] --do 'expect-text:[data-testid=grade-self]=67%' --do expect-visible:[data-testid=reference] --do expect-visible:[data-testid=input-media] --do expect-visible:[data-testid=next] --do check:fits-width --do check:touch-targets --do check:axe --do check:no-external --do check:console-clean --do shot:self-grade"
```

Pass condition: exit 0 on the four profiles. Each profile adds one input, so four rubric inputs exist after this VAL. The `expect-visible` limit of 5 s of `browse.py` is the upper bound; the item view of S07D shows the feedback from the `submit_input` response with no further request, and VAL_DEV_S13C_4 proves that the schedule changed in that request.

```gherkin
Scenario: VAL_DEV_S13C_4 The self-grade updates the schedule in the same request
  # covers: SYS_STUDY_SelfGradeAtOnce
  Given the inputs of VAL_DEV_S13C_3
  When the agent reads the learner record
  Then the rubric item has a review state with at least one repetition
```

```bash
run_val.sh VAL_DEV_S13C_4.1 -- "curl -sf -X POST -H 'content-type: application/json' -d '{\"now\": \"2026-12-15T09:00:00-03:00\"}' http://127.0.0.1:$ORGANON_PORT/api/v1/_test/clock > /dev/null"
run_val.sh VAL_DEV_S13C_4.2 -- "S=\$(jq -r .subject $EVIDENCE/vars.json); P=\$(jq -r .path $EVIDENCE/vars.json); I=\$(jq -r .rubric_item $EVIDENCE/vars.json); curl -sf -X POST -H 'content-type: application/json' -d \"{\\\"subject_id\\\": \\\"\$S\\\", \\\"path_id\\\": \\\"\$P\\\"}\" http://127.0.0.1:$ORGANON_PORT/api/v1/get_learner_record | tee $EVIDENCE/before_agent.json | jq -e --arg i \$I '[.review_states[] | select(.item_id == \$i)][0].reps >= 1'"
```

Pass condition: each command exits 0. Command 1 fixes the clock, so that `retrievability` in VAL_DEV_S13C_5 is computed at the same time.

```gherkin
Scenario: VAL_DEV_S13C_5 The agent reads the review queue and writes a grade that does not change the schedule
  # covers: SYS_STUDY_ReviewQueue, SYS_STUDY_AgentGrade
  Given four rubric inputs with a self-grade and no agent grade
  When the agent reads the review queue
  Then it lists the four inputs with their files, rubric and self-grade
  When the agent writes a grade with the levels "Clear layout" and "Each box has a label" for the first input
  Then the grade has the score 1.0, the queue lists three inputs, a second grade for the same input is refused, and the review state of the item is unchanged
```

```bash
cat > "$WORK/agent_grade.json" <<'JSON'
{"steps": [
  {"op": "get_review_queue", "body": {"subject_id": "${subject}", "path_id": "${path}"},
   "expect": "(.inputs | length == 4) and (.inputs | all((.files | length >= 1) and (.rubric.criteria | length == 2) and (.self_grade.score > 0.66 and .self_grade.score < 0.67)))",
   "save": {"input1": ".inputs[0].input_id"}},
  {"op": "put_agent_grade", "body": {"subject_id": "${subject}", "input_id": "${input1}", "levels": {"layout": 2, "labels": 1}, "comment": "Clear boxes. Add the name of the house."},
   "expect": ".score == 1"},
  {"op": "get_review_queue", "body": {"subject_id": "${subject}", "path_id": "${path}"}, "expect": ".inputs | length == 3"},
  {"op": "put_agent_grade", "body": {"subject_id": "${subject}", "input_id": "${input1}", "levels": {"layout": 0, "labels": 0}, "comment": "x"},
   "expect_status": 409, "expect": ".errors[0].code == \"duplicate\""}
]}
JSON
run_val.sh VAL_DEV_S13C_5.1 -- "apiseq.py $WORK/agent_grade.json --vars $EVIDENCE/vars.json"
run_val.sh VAL_DEV_S13C_5.2 -- "S=\$(jq -r .subject $EVIDENCE/vars.json); P=\$(jq -r .path $EVIDENCE/vars.json); I=\$(jq -r .rubric_item $EVIDENCE/vars.json); curl -sf -X POST -H 'content-type: application/json' -d \"{\\\"subject_id\\\": \\\"\$S\\\", \\\"path_id\\\": \\\"\$P\\\"}\" http://127.0.0.1:$ORGANON_PORT/api/v1/get_learner_record > $EVIDENCE/after_agent.json && test \"\$(jq -cS --arg i \$I '[.review_states[] | select(.item_id == \$i)]' $EVIDENCE/before_agent.json)\" = \"\$(jq -cS --arg i \$I '[.review_states[] | select(.item_id == \$i) ]' $EVIDENCE/after_agent.json)\""
```

Pass condition: each command exits 0. Command 2 compares the whole review state of the item before and after the agent grade.

```gherkin
Scenario: VAL_DEV_S13C_6 The history shows the self-grade and the agent grade side by side, with the media
  # covers: SYS_STUDY_AgentGrade, SYS_STUDY_MediaCompare
  Given the agent grade of VAL_DEV_S13C_5
  When the learner opens the history of the rubric item and chooses two attempts
  Then the two attempts show side by side, each with its photo
  And the graded attempt shows the self-grade and the agent grade with its comment
```

```bash
run_val.sh VAL_DEV_S13C_6 -- "browse.py --val VAL_DEV_S13C_6 --do \"goto:/#/history/item/\$(jq -r .rubric_item $EVIDENCE/vars.json)\" --do expect-count:[data-testid=history-entry]=4 --do 'tap:[data-testid=history-entry] >> nth=0 >> input[type=checkbox]' --do 'tap:[data-testid=history-entry] >> nth=1 >> input[type=checkbox]' --do expect-visible:[data-testid=history-compare] --do 'expect-count:[data-testid=history-compare] [data-testid=input-media]=2' --do expect-count:[data-testid=grade-agent]=1 --do 'expect-text:[data-testid=grade-agent]=Add the name of the house' --do 'eval:(() => { const a = document.querySelector(\"[data-testid=grade-agent]\").getBoundingClientRect(); const s = document.querySelector(\"[data-testid=grade-agent]\").closest(\"[data-testid=history-entry]\").querySelector(\"[data-testid=grade-self]\").getBoundingClientRect(); return window.innerWidth >= 600 ? Math.abs(a.top - s.top) < 4 : a.top >= s.bottom - 1; })()=true' --do check:fits-width --do check:touch-targets --do check:axe --do check:console-clean --do shot:history-grades"
```

Pass condition: exit 0 on the four profiles. On screens of 600 CSS pixels and wider the two grades are on one row; below, the agent grade is under the self-grade. `history-compare` is the side-by-side block of S09C.

```gherkin
Scenario: VAL_DEV_S13C_7 The agent guide names the two new operations, and all tests pass
  # covers: SYS_STUDY_ReviewQueue, SYS_STUDY_Rubric
  When the verifier runs the guide contract test and every test
  Then no test fails and the guide lists get_review_queue and put_agent_grade
```

```bash
run_val.sh VAL_DEV_S13C_7.1 -- "sed -n '/^## Operations used\$/,/^## /p' AGENT_GUIDE.md | grep -qx -- '- \`get_review_queue\`' && sed -n '/^## Operations used\$/,/^## /p' AGENT_GUIDE.md | grep -qx -- '- \`put_agent_grade\`'"
run_val.sh VAL_DEV_S13C_7.2 -- "python -m pytest -q tests testes"
```

Pass condition: each command exits 0.

After the last VAL: `serve.sh stop`.

## 8. Out of scope

- Audio graders that score a recording (S16A).
- Practice tasks with metrics (S14E).
- Any grade by a language model inside the platform ([decision 0010](../../decisions/0010-optional-later-agent-grade.md)): the agent grade comes from outside through the API.
- Conversion of media files; files are stored as uploaded.
