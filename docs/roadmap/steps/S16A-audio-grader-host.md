# S16A: Audio grader host and the kit fixture grader

Wave 12 (after S13C). Model class: low-budget implementer (a host on a finished contract). Size: M. Slice: 16.

## 1. Goal

Run audio-grader plugins: when the learner records or uploads an input of an item type that names an audio grader, the grade service sends the recording and the reference of the item to the grader worker on the computer, stores the score and the errors with the input, and the web interface shows each error at its time on the recording.
Prove the host with a deterministic fixture grader built with the plugin kit. The grader has a server part, so its install needs the confirmation of the learner ([decision 0016](../../decisions/0016-plugin-isolation.md)).

- System requirement delivered: `SYS_STUDY_AudioGraderPlugin`.
- Acceptance scenarios: none names it; the kit fixture test and the VALs below verify it ([implementation-slices.md](../../architecture/implementation-slices.md), slice 16).

## 2. Depends on

| Step | What it gives |
|---|---|
| S09C | The recorder of the input views (`MediaRecorder`, upload after the end), the item view feedback, the History view |
| S02D (through S09C) | `install_plugin` with `awaiting_confirmation`, `confirm_plugin` and the confirmation view `#/paths/plugins`, `enable_plugin` with `plugin_not_confirmed`, plugin workers with the worker protocol of [README §8.1](../README.md#81-interface-ledger) |
| S02A (through S02D) | The audio-grader contract `audio-grader@1`, its template in `plugin-kit/templates/audio-grader/` and the kit check group "Audio grader" |
| S13C | `upload_input_file`, `submit_input` with `content.files`, the host file controls `mountFileControls` (`file-audio`, `uploaded-file`, `item-submit`) for item types with `accepts_files` |

## 3. Architecture slice

Components: `CMP_PluginHost`, `CMP_GradeService`, `CMP_InputViews` ([plugin-architecture.md §4.6](../../architecture/plugin-architecture.md), [learning-engine.md §4](../../architecture/learning-engine.md)).

```mermaid
flowchart TB
    rec[Learner records or picks a recording in the host page] --> up[upload_input_file of S13C: file of the input]
    up --> submit[submit_input with the file id]
    submit --> gs[Grade service: item type names an audio grader]
    gs --> worker[Plugin worker of the grader: audio_grade]
    worker --> res[score, errors with start and end times, segments]
    res --> store[grade row: score, rating, errors in steps_json]
    store --> view[Feedback and History: timeline with one marker per error; a tap plays from the error start]
```

### 3.1 Contract use

The audio-grader contract of [plugin-architecture.md §4.6](../../architecture/plugin-architecture.md), version `audio-grader@1`:

- Worker method `audio_grade`, params `{"recording_path": "<absolute path under files/inputs>", "reference": {"kind": "text" or "audio" or "midi" or "score", ...}, "body": {...}}`.
- Result `{"score": 0 to 1, "errors": [{"start_s", "end_s", "label", "message"}], "segments": [{"start_s", "end_s", "score"}] or absent}`.
- The host validates the result against `plugin-kit/contracts/grade-result.schema.json` (S02A) plus the audio fields; an invalid result is a grade error `plugin_result_invalid` and the input is stored with no grade and a message "The grader failed" to the learner.
- Time limit per request: `kind_fields.limits.time_ms` of the grader, at most 60 000 ms. On the limit the host stops the request, the input is stored with no grade, and the view shows "The grader took too long".

An item type uses a grader through its manifest: `kind_fields.audio_grader = "<plugin_id>@<major>"`. `enable_plugin` of the item type for a path refuses with 422 `schema_violation` (`field` `audio_grader`) when the grader is not enabled for the same path.

### 3.2 Modules

| Module | Public interface |
|---|---|
| `organon/engine/grade/audio.py` | `grade_audio(host: PluginHost, grader_ref: str, recording: Path, reference: dict, body: dict) -> AudioGradeResult(score, errors: list[AudioError], segments)`; raises `AudioGraderFailed(code)` |
| `organon/engine/grade/service.py` (S07B) | One new branch: an item type with `audio_grader` calls `grade_audio`; the score maps to the rating with the thresholds of the item type; `grade.steps_json` stores `{"errors": [...], "segments": [...]}` |
| `organon/web/static/js/inputs/audio-errors.js` | `renderErrorTimeline(container, {audioUrl, duration_s, errors})`: an `audio` element and a bar of the duration with one marker per error at `start_s / duration_s` of its width; each marker is a button with the label, the message as its accessible name, and `data-testid="audio-error"`, `data-start`, `data-end`; a tap sets `audio.currentTime = start_s` and plays |

The item view (S07D and S09C) calls `renderErrorTimeline` in the feedback of an input with errors. The History view (S09C) calls it for each attempt with errors.

### 3.3 The kit fixture grader and its item type

Two example plugins in the kit, built with `organon plugin new`:

| Folder | Plugin | Content |
|---|---|---|
| `plugin-kit/examples/fixture-audio-grader/` | `fixture-audio-grader` `1.0.0`, kind `audio-grader`, contract `audio-grader@1`, license `Apache-2.0`, `worker: worker/grader.py` | Deterministic rule: decode the recording with PyAV to mono 16 kHz; compute the RMS of each 50 ms window; a run of windows with RMS below 1% of full scale that lasts 1.0 s or more is one error `{"label": "pause", "message": "Pause of <n> s", "start_s", "end_s"}` (times of the first and last silent window, rounded to 0.05 s); `score = 1 - silent seconds / duration`, rounded to 0.001. Reference kind `text`; the rule does not read the text |
| `plugin-kit/examples/read-aloud/` | `read-aloud` `1.0.0`, kind `item-type`, contract `item-type@1`, no worker | Body `{"prompt": Markdown, "text": string}`; answer `{}`; input `{"files": [file_id]}`; `kind_fields`: `{"audio_grader": "fixture-audio-grader@1", "thresholds": {"fail_below": 0.5, "pass_at": 0.9}, "self_rated": false, "accepts_files": true, "host_submit": true}`; `needs.devices: ["microphone"]`; the frame shows the prompt and the text to read |

Fixtures of the grader (in `plugin-kit/examples/fixture-audio-grader/fixtures/`), made by `plugin-kit/examples/fixture-audio-grader/build_fixtures.py` from `tests/fixtures/corpus/es-recall-6s.wav`:

| File | Content | Expected |
|---|---|---|
| `recording-gap.wav` | The 6 s clip with samples set to 0 from 2.0 s to 3.5 s | One error, `start_s` 2.0 and `end_s` 3.5 (each within 0.2 s); score 0.75 within 0.02 |
| `recording-clean.wav` | The clip without a change | No error with a length of 1.0 s or more, unless the clip has one; the builder writes the measured result to `expected/recording-clean.json` |
| `expected/recording-gap.json` | `{"score": 0.75, "tolerance": 0.02, "errors": [{"start_s": 2.0, "end_s": 3.5, "label": "pause"}]}` | Used by the kit check group "Audio grader" |

### 3.4 Must not change

The audio-grader contract and the kit checks (S02A), the plugin host install and confirmation rules (S02D), the recorder of S09C and the file controls of S13C, the scheduler, `tools/verify/`, `tests/fixtures/corpus/`, the existing installation.

## 4. Frameworks and libraries

av 16.0.1 (decode in the fixture grader), numpy 2.5.5 (RMS), the worker protocol of S02D; playwright 1.65.3 and pytest 9.2.0 for tests. No new package.

## 5. Files to create or change

```text
plugin-kit/examples/fixture-audio-grader/
  plugin.json  README.md  worker/grader.py  build_fixtures.py
  fixtures/recording-gap.wav  fixtures/recording-clean.wav  fixtures/expected/*.json
plugin-kit/examples/read-aloud/
  plugin.json  README.md  schemas/*.schema.json  frame/index.html  frame/main.js  fixtures/...
organon/engine/grade/audio.py
organon/engine/grade/service.py                  audio grader branch
organon/plugins/host.py                          enable rule for audio_grader
organon/web/static/js/inputs/audio-errors.js
organon/web/static/js/sections/item.js           timeline in the feedback
organon/web/static/js/sections/history.js        timeline per attempt
tests/unit/grade/test_audio_grade.py
tests/integration/test_audio_grader_host.py
tests/e2e/test_audio_errors.py
```

## 6. Tests to write first

| Test | Proves |
|---|---|
| `test_audio_grade.py::test_invalid_result_is_typed_error` | A stub worker that returns `{"score": 2}` gives `plugin_result_invalid` |
| `test_audio_grade.py::test_time_limit_stops_request` | A stub worker that sleeps gives the time-limit error within the limit + 1 s |
| `test_audio_grader_host.py::test_gap_recording_error_times` | The fixture grader on `recording-gap.wav` gives one error at 2.0 to 3.5 s within 0.2 s |
| `test_audio_grader_host.py::test_errors_stored_with_input` | `grade.steps_json.errors` holds the errors after `submit_input` |
| `test_audio_grader_host.py::test_item_type_needs_enabled_grader` | Enabling `read-aloud` before the grader gives 422 with `field` `audio_grader` |
| `test_audio_errors.py::test_marker_seeks_audio` | A tap on a marker sets `currentTime` to its start within 0.1 s |
| `organon plugin check plugin-kit/examples/fixture-audio-grader` | Every kit check passes, the audio grader group included |

## 7. VALs

Setup: [protocol §3](../verification-protocol.md#3-setup-from-a-clean-clone) with `STEP=S16A`, then `serve.sh start`.
Run SEED_SUBJECT, SEED_CORPUS and SEED_PATH of [protocol §7.3](../verification-protocol.md#73-seeds) with `--vars $EVIDENCE/vars.json`.

```gherkin
Scenario: VAL_DEV_S16A_1 The fixture grader passes its kit checks offline
  # covers: SYS_STUDY_AudioGraderPlugin
  Given the clean clone
  When the verifier runs organon plugin check on the two example plugins
  Then every check passes, and the audio grader check reports the gap error within 0.2 s
```

```bash
run_val.sh VAL_DEV_S16A_1.1 -- "organon plugin check plugin-kit/examples/fixture-audio-grader > $EVIDENCE/check_grader.json; jq -e '([.checks[] | select(.status == \"failed\")] | length == 0) and ([.checks[] | select(.id | startswith(\"audio\"))] | length >= 1)' $EVIDENCE/check_grader.json"
run_val.sh VAL_DEV_S16A_1.2 -- "organon plugin check plugin-kit/examples/read-aloud > $EVIDENCE/check_item.json; jq -e '[.checks[] | select(.status == \"failed\")] | length == 0' $EVIDENCE/check_item.json"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S16A_2 A grader with a server part is not enabled until the learner confirms it
  # covers: SYS_STUDY_AudioGraderPlugin
  Given the fixture grader is installed through the API
  Then its state is awaiting_confirmation and it names its server part
  And enable_plugin refuses it with plugin_not_confirmed
  When the learner confirms it in the web interface of the computer
  Then enable_plugin accepts it, and the read-aloud item type can be enabled for the path
```

```bash
cat > "$WORK/install_grader.json" <<'JSON'
{"steps": [
  {"op": "install_plugin", "body": {"source_path": "${PWD}/plugin-kit/examples/fixture-audio-grader"},
   "expect": "(.state == \"awaiting_confirmation\") and (.server_parts | index(\"worker/grader.py\") != null)"},
  {"op": "enable_plugin", "body": {"subject_id": "${subject}", "path_id": "${path}", "plugin_id": "fixture-audio-grader", "major": 1},
   "expect_status": 409, "expect": ".errors[0].code == \"plugin_not_confirmed\""},
  {"op": "install_plugin", "body": {"source_path": "${PWD}/plugin-kit/examples/read-aloud"}, "expect": ".state == \"confirmed\""}
]}
JSON
cat > "$WORK/enable_grader.json" <<'JSON'
{"steps": [
  {"op": "enable_plugin", "body": {"subject_id": "${subject}", "path_id": "${path}", "plugin_id": "fixture-audio-grader", "major": 1}},
  {"op": "enable_plugin", "body": {"subject_id": "${subject}", "path_id": "${path}", "plugin_id": "read-aloud", "major": 1}},
  {"op": "add_items", "body": {"subject_id": "${subject}", "path_id": "${path}", "items": [
    {"type": "read-aloud@1", "unit_id": "${leaf1}", "body": {"prompt": "Read the first sentence aloud.", "text": "En un lugar de la Mancha, de cuyo nombre no quiero acordarme"}, "answer": {},
     "citations": [{"passage_id": "${p1}", "quote": "En un lugar de la Mancha"}]}]}, "save": {"read_item": ".item_ids[0]"}}
]}
JSON
run_val.sh VAL_DEV_S16A_2.1 -- "apiseq.py $WORK/install_grader.json --vars $EVIDENCE/vars.json"
run_val.sh VAL_DEV_S16A_2.2 -- "browse.py --val VAL_DEV_S16A_2 --profiles desktop --do goto:/#/paths/plugins --do 'expect-text:[data-testid=plugin-card-fixture-audio-grader-1.0.0]=fixture-audio-grader' --do 'expect-text:[data-testid=plugin-card-fixture-audio-grader-1.0.0]=worker/grader.py' --do shot:pending --do 'click:[data-testid=plugin-card-fixture-audio-grader-1.0.0] >> [data-testid=confirm-fixture-audio-grader-1.0.0]' --do expect-count:[data-testid=plugin-card-fixture-audio-grader-1.0.0]=0 --do shot:confirmed"
run_val.sh VAL_DEV_S16A_2.3 -- "apiseq.py $WORK/enable_grader.json --vars $EVIDENCE/vars.json"
```

Pass condition: each command exits 0. The test ids `plugin-card-fixture-audio-grader-1.0.0` and `confirm-fixture-audio-grader-1.0.0` are those of the confirmation view of S02D.

```gherkin
Scenario: VAL_DEV_S16A_3 A recording shows each error at its time on the recording
  # covers: SYS_STUDY_AudioGraderPlugin
  Given the read-aloud item
  When the learner picks the recording with a pause from 2.0 s to 3.5 s and submits it
  Then the feedback shows one error marker that starts at 2.0 s and ends at 3.5 s, within 0.2 s
  And a tap on the marker moves the playback to the start of the error
  And the page fits the screen and passes the accessibility check
```

```bash
run_val.sh VAL_DEV_S16A_3 -- "browse.py --val VAL_DEV_S16A_3 --do \"goto:/#/item/\$(jq -r .read_item $EVIDENCE/vars.json)\" --do upload:[data-testid=file-audio]=plugin-kit/examples/fixture-audio-grader/fixtures/recording-gap.wav --do expect-visible:[data-testid=uploaded-file] --do tap:[data-testid=item-submit] --do expect-count:[data-testid=audio-error]=1 --do 'eval:Math.abs(Number(document.querySelector(\"[data-testid=audio-error]\").dataset.start) - 2.0) <= 0.2 && Math.abs(Number(document.querySelector(\"[data-testid=audio-error]\").dataset.end) - 3.5) <= 0.2=true' --do tap:[data-testid=audio-error] --do wait-ms:300 --do 'eval:Math.abs(document.querySelector(\"[data-testid=audio-timeline] audio\").currentTime - Number(document.querySelector(\"[data-testid=audio-error]\").dataset.start)) <= 0.5=true' --do check:fits-width --do check:touch-targets --do check:axe --do check:no-external --do check:console-clean --do shot:audio-errors"
```

Pass condition: exit 0 on the four profiles. `item-submit` is the submit control of the host for items with `accepts_files` and no Submit button in the frame (S13C). The playback check allows 0.5 s for the 300 ms of play after the seek.

```gherkin
Scenario: VAL_DEV_S16A_4 The grade and the errors are stored with the input
  # covers: SYS_STUDY_AudioGraderPlugin
  Given the inputs of VAL_DEV_S16A_3
  When the agent reads the input history of the item
  Then each input has a plugin grade with the score 0.75 within 0.02 and one error of the label pause
```

```bash
run_val.sh VAL_DEV_S16A_4 -- "S=\$(jq -r .subject $EVIDENCE/vars.json); I=\$(jq -r .read_item $EVIDENCE/vars.json); curl -sf -X POST -H 'content-type: application/json' -d \"{\\\"subject_id\\\": \\\"\$S\\\", \\\"item_id\\\": \\\"\$I\\\"}\" http://127.0.0.1:$ORGANON_PORT/api/v1/get_input_history | jq -e '(.inputs | length == 4) and (.inputs | all(.grades | any(.grader == \"plugin\" and (.score - 0.75 | fabs) <= 0.02)))'"
```

Pass condition: exit 0. Four inputs: one per profile of VAL_DEV_S16A_3.

```gherkin
Scenario: VAL_DEV_S16A_5 A live recording on the computer and on the phone gets a grade
  # covers: SYS_STUDY_AudioGraderPlugin
  Given a fake microphone that plays the recording with a pause
  When the learner records for 6 s and stops
  Then the feedback shows a score and the error timeline
  limit: chromium-only
```

```bash
run_val.sh VAL_DEV_S16A_5 -- "browse.py --val VAL_DEV_S16A_5 --profiles desktop,pixel7 --fake-mic plugin-kit/examples/fixture-audio-grader/fixtures/recording-gap.wav --do \"goto:/#/item/\$(jq -r .read_item $EVIDENCE/vars.json)\" --do tap:[data-testid=record-start] --do wait-ms:6000 --do tap:[data-testid=record-stop] --do expect-visible:[data-testid=uploaded-file] --do tap:[data-testid=item-submit] --do expect-visible:[data-testid=audio-timeline] --do expect-visible:[data-testid=grade-score] --do shot:live-recording"
```

Pass condition: exit 0. The error times of a live recording depend on the start of the fake microphone, so this VAL checks only that the grade and the timeline show; VAL_DEV_S16A_3 checks the times. `record-start` and `record-stop` are the recorder ids of S09C; `grade-score` is the score of the feedback of S07D.

```gherkin
Scenario: VAL_DEV_S16A_6 All tests pass
  # covers: SYS_STUDY_AudioGraderPlugin
  When the verifier runs pytest on the new and the old tests
  Then no test fails
```

```bash
run_val.sh VAL_DEV_S16A_6 -- "python -m pytest -q tests testes"
```

Pass condition: exit 0.

After the last VAL: `serve.sh stop`.

## 8. Out of scope

- A real pronunciation or music grader. An agent builds it with the kit when a subject needs it.
- Graders for the reference kinds `audio`, `midi` and `score`; the host passes them through, and only the fixture grader of kind `text` is tested.
- Audio graders in the browser; the contract runs them in a server worker.
