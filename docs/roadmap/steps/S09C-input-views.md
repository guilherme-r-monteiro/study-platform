# S09C: Record recall, Write, Debate, History and flag views

Wave 10. Model class: low-budget implementer (views over existing operations). Size: L. Slice: 9.

## 1. Goal

Add the input views of the web interface: Record recall (spoken with the microphone, or written) with the idea units to mark; Write and Debate; the History of an item or a unit with two attempts side by side and the weak points; the flag control and the confidence control in the item view; the pretest offer in Today; and the confirmation dialog that moves the existing subject to the unit recall.

- System requirements delivered: `SYS_STUDY_AudioRecall` (recorder on the computer and the phone), `SYS_STUDY_IdeaUnitRecall`, `SYS_STUDY_WrittenInput`, `SYS_STUDY_InputHistory`, `SYS_STUDY_ItemFlag`, `SYS_STUDY_ConfidenceRating`, `SYS_STUDY_Pretest`, `SYS_STUDY_WeakPoints` (the views).
- Acceptance scenarios moved forward: `VAL_STUDY_InputsStoredAndCompared`, `VAL_STUDY_FreeDebate`.

## 2. Depends on

| Step | What it gives |
|---|---|
| S09B | `start_recall`, `upload_recall_audio`, `get_recall`, `finish_recall`, `list_due_recalls`, `get_unit_recall_state`, `start_unit_recall` |
| S09A (through S09B) | `submit_written`, `get_input_history`, `get_weak_points`, `flag_item`, the `pretest` list of `get_today`, the confidence rule |
| S07D | The shell sections, the item view at `#/item/<item_id>` with the frame host, Today, the render pipeline |

## 3. Architecture slice

Components: `CMP_InputViews`, `CMP_TrackingViews` (History), `CMP_StudyViews` (Today pretest offer).
Read first: [web-interface.md §2 and §4](../../architecture/web-interface.md), [learning-engine.md §3 and §6](../../architecture/learning-engine.md), the approved mockups `docs/design/record-recall.html`, `docs/design/item.html`, `docs/design/history.html` (D0), the reuse note: the recorder of `pscpp/gravar.py` and `pscpp/web/static/app.js`.

### 3.1 Modules and behavior

| Module | Route | Behavior |
|---|---|---|
| `organon/web/static/js/sections/recall.js` | `#/recall` and `#/recall/<unit_id>` | Without a unit: the due recalls of the active path (`list_due_recalls`) and, when `get_unit_recall_state` gives `legacy: true, enabled: false`, a banner with the button "Move to unit recall". With a unit: buttons "Speak" and "Write". Speak: `MediaRecorder` on `getUserMedia({audio: true})`, record and stop buttons, a timer; after stop, upload with `upload_recall_audio`, then poll `get_recall` each 2 s until `transcript_state` is `done` or `failed`. Write: a text area. Both: the list of idea units as check boxes (each one a `label` with the idea text, at least 44 pixels high); the learner can mark them before the transcript is ready; "Finish" calls `finish_recall` and shows "Score: <p>% (<m> of <n>). Next recall: <date>" |
| `organon/web/static/js/recorder.js` | none | `createRecorder({onStop})`: picks the first supported type of `audio/webm;codecs=opus`, `audio/mp4`, `audio/ogg`; returns `start()`, `stop() -> Promise<Blob>`, `state`. On a refusal of the microphone it shows "Microphone not allowed" and keeps the Write mode |
| `organon/web/static/js/dialog.js` | none | `confirmDialog({title, text, confirmLabel, cancelLabel}) -> Promise<boolean>` with the `<dialog>` element. It never uses `window.confirm` |
| `organon/web/static/js/sections/write.js` | `#/write/<unit_id>` | A select "Summary" or "Debate", a text area, "Save" (`submit_written` with the measured seconds); after save, "Saved on <date and time>" and a link to the history of the unit |
| `organon/web/static/js/sections/history.js` | `#/history/item/<item_id>`, `#/history/unit/<unit_id>` | The inputs in time order (`get_input_history`): date and time, kind, context, the content (text, choice, transcript), the grades, the confidence, a source link. Each entry has a "Compare" check box; with two checked, a side-by-side block shows the two entries (two columns from 600 pixels, one above the other below 600 pixels). For a unit: a "Weak points" list from `get_weak_points` (`unit_id` set), each with "wrong / answered" and a link to the item history |
| `organon/web/static/js/sections/item.js` | `#/item/<item_id>` (S07D) | Changed: a "Flag" button opens a `<dialog>` with a reason field (required) and "Send"; after `flag_item`, the view shows "Flagged. The item leaves your sessions." and goes to the next item. When the context of the item is `test` (from the session, or the query `?context=test`), two buttons "Sure" and "Not sure" show before "Submit"; "Submit" stays off until one is chosen |
| `organon/web/static/js/sections/today.js` | `#/today` (S07D) | Changed: when `get_today` gives `pretest` entries, a banner "Pretest: try these before you study the unit" with "Start pretest" and "Skip". Pretest entries are sent with `context = "pretest"`; their feedback says "Pretest answers do not change your schedule" |
| `organon/web/static/css/inputs.css` | none | Layout from the design tokens; one column below 600 pixels |

`data-testid` values: `recall-due`, `recall-speak`, `recall-write`, `recall-record`, `recall-stop`, `recall-status`, `recall-transcript`, `recall-text`, `recall-idea`, `recall-finish`, `recall-result`, `unit-recall-banner`, `unit-recall-start`, `dialog-confirm`, `dialog-cancel`, `write-kind`, `write-text`, `write-save`, `write-saved`, `history-entry`, `history-compare`, `history-side-by-side`, `history-pane`, `weak-points`, `weak-row`, `item-flag`, `flag-reason`, `flag-send`, `flag-done`, `confidence-sure`, `confidence-not-sure`, `item-submit`, `pretest-banner`, `pretest-start`, `pretest-skip`.

### 3.2 Operations used

All from S09A and S09B, plus `get_today`, `submit_input` (S07B). No new operation. The `Origin` header of the browser satisfies the rule of `start_unit_recall`.

### 3.3 Must not change

The server code and the operations, `pscpp/`, `tools/verify/`, `tests/fixtures/corpus/`, the frame host protocol of S02C.

## 4. Frameworks and libraries

No new library. Browser APIs: `MediaRecorder`, `getUserMedia`, `<dialog>`, `fetch` with `FormData`. Tests: playwright 1.65.3, pytest 9.2.0.

## 5. Files to create or change

```text
organon/web/static/js/sections/recall.js  organon/web/static/js/sections/write.js
organon/web/static/js/sections/history.js  organon/web/static/js/sections/item.js
organon/web/static/js/sections/today.js  organon/web/static/js/recorder.js  organon/web/static/js/dialog.js
organon/web/static/css/inputs.css
tests/e2e/test_recall_view.py  tests/e2e/test_write_view.py  tests/e2e/test_history_view.py
tests/e2e/test_flag_and_confidence.py  tests/e2e/test_unit_recall_opt_in.py
```

## 6. Tests to write first

| Test | Proves |
|---|---|
| `test_recall_view.py::test_spoken_recall_uploads_and_shows_transcript` | With the fake microphone, record, stop and upload give a transcript area (with a stub transcriber in test mode) |
| `test_recall_view.py::test_marks_before_transcript_are_kept` | Idea units marked while the transcript is pending stay marked when it arrives |
| `test_recall_view.py::test_microphone_refusal_keeps_write_mode` | A denied permission shows "Microphone not allowed" and the Write mode works |
| `test_write_view.py::test_summary_and_debate_saved` | Both kinds save and show "Saved on" |
| `test_history_view.py::test_two_checked_entries_show_side_by_side` | Two check boxes give two panes |
| `test_history_view.py::test_third_check_is_refused` | A third check box stays off while two are checked |
| `test_flag_and_confidence.py::test_flag_needs_reason` | "Send" with an empty reason shows a field error and sends nothing |
| `test_flag_and_confidence.py::test_submit_off_until_confidence` | On a test item, "Submit" is off until "Sure" or "Not sure" |
| `test_unit_recall_opt_in.py::test_cancel_keeps_agenda` | "Cancel" in the dialog sends no request |

## 7. VALs

Setup: [protocol §3](../verification-protocol.md#3-setup-from-a-clean-clone) with `STEP=S09C`, `organon setup`, `serve.sh start`, then SEED_SUBJECT, SEED_CORPUS, SEED_PATH, SEED_ITEMS, SEED_SESSION, SEED_TODAY and the helper `$WORK/post.sh` of [S09A](S09A-inputs-and-flags.md#7-vals). Then make the first leaf unit studied and due:

```bash
S=$(jq -r .subject $EVIDENCE/vars.json); X=$(jq -r .session $EVIDENCE/vars.json); I1=$(jq -r .item1 $EVIDENCE/vars.json); I3=$(jq -r .item3 $EVIDENCE/vars.json)
U1=$(jq -r .leaf1 $EVIDENCE/vars.json); U2=$(jq -r .leaf2 $EVIDENCE/vars.json); A=$(jq -r .path $EVIDENCE/vars.json)
$WORK/post.sh submit_input "{\"subject_id\": \"$S\", \"session_id\": \"$X\", \"item_id\": \"$I1\", \"context\": \"review\", \"content\": {\"rating\": 3}, \"started_at\": \"2026-12-07T08:05:00-03:00\", \"seconds\": 6}" > /dev/null
for t in 08:30 08:31; do $WORK/post.sh submit_input "{\"subject_id\": \"$S\", \"session_id\": \"$X\", \"item_id\": \"$I3\", \"context\": \"review\", \"content\": {\"selected\": [0]}, \"started_at\": \"2026-12-07T$t:00-03:00\", \"seconds\": 7}" > /dev/null; done
$WORK/post.sh _test/clock '{"now": "2026-12-08T08:00:00-03:00"}' > /dev/null
```

```gherkin
Scenario: VAL_DEV_S09C_1 A spoken recall is recorded in the browser, transcribed and scored by the marked idea units
  # covers: SYS_STUDY_AudioRecall, SYS_STUDY_IdeaUnitRecall
  Given the first leaf unit is due and the browser has a microphone
  When the learner taps Speak, records 3 s, stops, waits for the transcript, marks every idea unit and taps Finish
  Then the page shows "Score: 100%" and the next recall date
```

```bash
run_val.sh VAL_DEV_S09C_1 -- "browse.py --val VAL_DEV_S09C_1 --profiles desktop,phone360,pixel7 --fake-mic tests/fixtures/corpus/es-recall-6s.wav --do goto:/#/recall --do 'expect-visible:[data-testid=recall-due]' --do goto:/#/recall/$U1 --do 'tap:[data-testid=recall-speak]' --do 'tap:[data-testid=recall-record]' --do wait-ms:3000 --do 'tap:[data-testid=recall-stop]' --do 'expect-visible-within:[data-testid=recall-transcript]=180000' --do 'eval:(()=>{const b=[...document.querySelectorAll(\"[data-testid=recall-idea] input\")];b.forEach(x=>{if(!x.checked)x.click()});return b.length>0})()=true' --do 'tap:[data-testid=recall-finish]' --do 'expect-text:[data-testid=recall-result]=Score: 100%' --do 'expect-text:[data-testid=recall-result]=Next recall' --do check:fits-width --do check:touch-targets --do check:axe --do check:no-external --do check:console-clean --do shot:recall-done"
run_val.sh VAL_DEV_S09C_1.api -- "$WORK/post.sh get_input_history \"{\\\"subject_id\\\": \\\"$S\\\", \\\"unit_id\\\": \\\"$U1\\\"}\" | jq -e '[.inputs[] | select(.kind == \"recall\" and .content.mode == \"spoken\")] | length == 3 and all(.grades[0].score == 1)'"
```

Pass condition: both commands exit 0. Limit: `chromium-only` (WebKit has no fake microphone). The three spoken recalls come from the three Chromium profiles.

```gherkin
Scenario: VAL_DEV_S09C_2 A written recall, a summary and a debate work on each profile
  # covers: SYS_STUDY_IdeaUnitRecall, SYS_STUDY_WrittenInput
  Given the second leaf unit
  When the learner writes a recall and marks no idea unit
  Then the page shows "Score: 0%"
  When the learner saves a summary and a debate of the first unit
  Then the page shows "Saved on" each time
```

```bash
run_val.sh VAL_DEV_S09C_2 -- "browse.py --val VAL_DEV_S09C_2 --do goto:/#/recall/$U2 --do 'tap:[data-testid=recall-write]' --do 'fill:[data-testid=recall-text]=No recuerdo nada.' --do 'tap:[data-testid=recall-finish]' --do 'expect-text:[data-testid=recall-result]=Score: 0%' --do goto:/#/write/$U1 --do 'eval:(()=>{const s=document.querySelector(\"[data-testid=write-kind]\");s.value=\"summary\";s.dispatchEvent(new Event(\"change\"));return true})()=true' --do 'fill:[data-testid=write-text]=Un hidalgo vive en la Mancha.' --do 'tap:[data-testid=write-save]' --do 'expect-text:[data-testid=write-saved]=Saved on' --do goto:/#/write/$U1 --do 'eval:(()=>{const s=document.querySelector(\"[data-testid=write-kind]\");s.value=\"debate\";s.dispatchEvent(new Event(\"change\"));return true})()=true' --do 'fill:[data-testid=write-text]=Prefiero pedir tapas en la Mancha.' --do 'tap:[data-testid=write-save]' --do 'expect-text:[data-testid=write-saved]=Saved on' --do check:fits-width --do check:touch-targets --do check:axe --do check:no-external --do check:console-clean --do shot:write"
run_val.sh VAL_DEV_S09C_2.api -- "$WORK/post.sh get_input_history \"{\\\"subject_id\\\": \\\"$S\\\", \\\"unit_id\\\": \\\"$U1\\\"}\" | jq -e '([.inputs[] | select(.kind == \"summary\")] | length == 4) and ([.inputs[] | select(.kind == \"debate\")] | length == 4)'"
```

Pass condition: both commands exit 0 (four profiles, so four summaries and four debates).

```gherkin
Scenario: VAL_DEV_S09C_3 The history shows two attempts side by side and the weak points
  # covers: SYS_STUDY_InputHistory, SYS_STUDY_WeakPoints
  Given four summaries of the first unit and two wrong answers to the choice item
  When the learner opens the history of the unit and checks two entries
  Then two panes show side by side, each entry has a date and a source link
  And the weak points list the choice item with "2 / 2"
```

```bash
run_val.sh VAL_DEV_S09C_3 -- "browse.py --val VAL_DEV_S09C_3 --do goto:/#/history/unit/$U1 --do 'expect-visible:[data-testid=history-entry]' --do 'eval:[...document.querySelectorAll(\"[data-testid=history-entry]\")].every(e=>/\\d{4}-\\d{2}-\\d{2}/.test(e.textContent) && e.querySelector(\"a[href^=\\\"#/source/\\\"],a[href^=\\\"#/read/\\\"]\"))=true' --do 'tap:[data-testid=history-compare] >> nth=0' --do 'tap:[data-testid=history-compare] >> nth=1' --do 'expect-count:[data-testid=history-side-by-side] [data-testid=history-pane]=2' --do 'expect-text:[data-testid=weak-row] >> nth=0=2 / 2' --do check:fits-width --do check:touch-targets --do check:axe --do check:console-clean --do shot:history-compare"
```

Pass condition: exit 0 on all four profiles.

```gherkin
Scenario: VAL_DEV_S09C_4 A test item asks for confidence before submit, and the confidence is stored
  # covers: SYS_STUDY_ConfidenceRating
  Given the choice item opened as a test item
  When the learner taps the correct option
  Then Submit is off
  When the learner taps "Not sure" and Submit
  Then the history of the item has a test input with the confidence "not_sure"
```

```bash
run_val.sh VAL_DEV_S09C_4 -- "browse.py --val VAL_DEV_S09C_4 --profiles desktop --do \"goto:/#/item/$I3?context=test\" --do 'expect-visible:[data-testid=item-submit]' --do 'eval:document.querySelector(\"[data-testid=item-submit]\").disabled=true' --do 'tap:[data-testid=confidence-not-sure]' --do 'eval:document.querySelector(\"[data-testid=item-submit]\").disabled=false' --do check:axe --do shot:confidence"
run_val.sh VAL_DEV_S09C_4.layout -- "browse.py --val VAL_DEV_S09C_4_layout --do \"goto:/#/item/$I3?context=test\" --do 'expect-visible:[data-testid=confidence-sure]' --do check:fits-width --do check:touch-targets --do check:axe --do check:console-clean --do shot:confidence-layout"
```

Pass condition: both commands exit 0. The submit itself goes through the frame of the item type, which S07D verifies; the stored confidence is checked by `VAL_DEV_S09A_2`.

```gherkin
Scenario: VAL_DEV_S09C_5 A flag from the item view removes the item from the session
  # covers: SYS_STUDY_ItemFlag
  Given the choice item in the item view
  When the learner taps Flag, writes a reason and taps Send
  Then the page shows "Flagged" and the open flags of the path list the item
  And today does not hold the item
```

```bash
run_val.sh VAL_DEV_S09C_5 -- "browse.py --val VAL_DEV_S09C_5 --profiles pixel7 --do goto:/#/item/$I3 --do 'tap:[data-testid=item-flag]' --do 'tap:[data-testid=flag-send]' --do 'expect-hidden:[data-testid=flag-done]' --do 'fill:[data-testid=flag-reason]=La opción correcta está mal.' --do 'tap:[data-testid=flag-send]' --do 'expect-text:[data-testid=flag-done]=Flagged' --do check:fits-width --do check:touch-targets --do check:axe --do shot:flagged"
run_val.sh VAL_DEV_S09C_5.api -- "$WORK/post.sh _test/run_jobs '{}' > /dev/null && $WORK/post.sh list_flags \"{\\\"subject_id\\\": \\\"$S\\\", \\\"path_id\\\": \\\"$A\\\", \\\"state\\\": \\\"open\\\"}\" | jq -e --arg i $I3 '[.flags[] | select(.item_id == \$i)] | length == 1' && $WORK/post.sh get_today \"{\\\"subject_id\\\": \\\"$S\\\", \\\"device\\\": \\\"phone\\\"}\" | jq -e --arg i $I3 '[.items[], .pretest[] | select(.item_id == \$i)] | length == 0'"
```

Pass condition: both commands exit 0. The first Send with an empty reason must not flag the item (`flag-done` stays hidden).

```gherkin
Scenario: VAL_DEV_S09C_6 Today offers a pretest for a new unit
  # covers: SYS_STUDY_Pretest
  Given a third leaf unit added to the path with one item and no input
  When the learner opens Today
  Then the pretest banner shows, and Skip hides it
```

```bash
L3=$($WORK/post.sh get_outline "{\"subject_id\": \"$S\"}" | jq -r '[.. | objects | select(.is_leaf == true)][2].unit_id')
P3=$($WORK/post.sh get_unit "{\"subject_id\": \"$S\", \"unit_id\": \"$L3\", \"format\": \"passages\"}" | jq -r '.passages[0].passage_id')
Q3=$($WORK/post.sh get_unit "{\"subject_id\": \"$S\", \"unit_id\": \"$L3\", \"format\": \"passages\"}" | jq -r '.passages[0].text[0:30]')
$WORK/post.sh put_path "{\"subject_id\": \"$S\", \"document\": {\"schema_version\": 1, \"id\": \"spanish-travel\", \"title\": \"Spanish\", \"goal\": \"travel\", \"time_target\": {\"valid_from\": \"2026-12-01\", \"minutes\": {\"mon\": 30, \"tue\": 30, \"wed\": 30, \"thu\": 30, \"fri\": 30, \"sat\": 30, \"sun\": 30}}, \"units\": [\"$U1\", \"$U2\", \"$L3\"]}}" > /dev/null
$WORK/post.sh add_items "{\"subject_id\": \"$S\", \"path_id\": \"$A\", \"items\": [{\"type\": \"flashcard@1\", \"unit_id\": \"$L3\", \"body\": {\"front\": \"Capítulo 3\"}, \"answer\": {\"back\": \"$Q3\"}, \"citations\": [{\"passage_id\": \"$P3\", \"quote\": \"$Q3\"}]}]}" > /dev/null
$WORK/post.sh _test/prebuild "{\"subject_id\": \"$S\", \"path_id\": \"$A\"}" > /dev/null
run_val.sh VAL_DEV_S09C_6 -- "browse.py --val VAL_DEV_S09C_6 --do goto:/#/today --do 'expect-visible:[data-testid=pretest-banner]' --do check:fits-width --do check:touch-targets --do check:axe --do shot:pretest --do 'tap:[data-testid=pretest-skip]' --do 'expect-hidden:[data-testid=pretest-banner]' --do check:console-clean"
```

Pass condition: `VAL_DEV_S09C_6` exits 0 on all four profiles.

```gherkin
Scenario: VAL_DEV_S09C_7 The existing subject moves to unit recall only after the learner confirms
  # covers: SYS_STUDY_AudioRecall
  Given the existing database registered as the only subject
  When the learner opens Record recall on the phone, taps "Move to unit recall" and taps Cancel
  Then unit recall stays off
  When the learner does the same on the computer and taps Confirm
  Then unit recall is on and the banner is gone
```

```bash
serve.sh stop
python - "$WORK/legacy-s09c.sqlite" <<'PY'
import sys
from pscpp import db
con = db.conectar(sys.argv[1])
con.execute("INSERT INTO biblio_arquivo(arquivo, obra) VALUES ('a.pptx', 'Obra')")
con.execute("INSERT INTO biblio_secao(id, arquivo, obra, titulo, ordem) VALUES (1, 'a.pptx', 'Obra', 'Seccion 1', 1)")
con.execute("INSERT INTO topico_secao(topico, secao, origem, score) VALUES (10, 1, 'titulo', 1)")
con.execute("INSERT INTO giro_evento(topico, data, recall) VALUES (10, '2026-11-01', 0.8)")
con.commit()
PY
export ORGANON_LEGACY_DB=$WORK/legacy-s09c.sqlite ORGANON_HOME_MAIN=$ORGANON_HOME ORGANON_HOME=$WORK/home-legacy-s09c
serve.sh start
L=$($WORK/post.sh list_subjects '{}' | jq -r '.subjects[0].subject_id')
run_val.sh VAL_DEV_S09C_7.1 -- "browse.py --val VAL_DEV_S09C_7 --profiles phone360 --do goto:/#/recall --do 'tap:[data-testid=unit-recall-start]' --do 'expect-visible:dialog[open]' --do check:axe --do shot:opt-in-dialog --do 'tap:[data-testid=dialog-cancel]' --do 'expect-visible:[data-testid=unit-recall-banner]'"
run_val.sh VAL_DEV_S09C_7.2 -- "$WORK/post.sh get_unit_recall_state \"{\\\"subject_id\\\": \\\"$L\\\"}\" | jq -e '.enabled == false'"
run_val.sh VAL_DEV_S09C_7.3 -- "browse.py --val VAL_DEV_S09C_7b --profiles desktop --do goto:/#/recall --do 'tap:[data-testid=unit-recall-start]' --do 'tap:[data-testid=dialog-confirm]' --do 'expect-hidden:[data-testid=unit-recall-banner]' --do shot:opt-in-done"
run_val.sh VAL_DEV_S09C_7.4 -- "$WORK/post.sh get_unit_recall_state \"{\\\"subject_id\\\": \\\"$L\\\"}\" | jq -e '.enabled == true'"
serve.sh stop; unset ORGANON_LEGACY_DB; export ORGANON_HOME=$ORGANON_HOME_MAIN
```

Pass condition: each of the four commands exits 0. The VAL writes a new database file and uses a new `ORGANON_HOME`, so it does not share rows or the legacy subject with S09B.

```gherkin
Scenario: VAL_DEV_S09C_8 The e2e tests pass
  # covers: SYS_STUDY_AudioRecall, SYS_STUDY_WrittenInput, SYS_STUDY_InputHistory, SYS_STUDY_ItemFlag
  Given the clean clone
  When the verifier runs the e2e tests of the step
  Then no test fails
```

```bash
run_val.sh VAL_DEV_S09C_8 -- "python -m pytest -q tests/e2e/test_recall_view.py tests/e2e/test_write_view.py tests/e2e/test_history_view.py tests/e2e/test_flag_and_confidence.py tests/e2e/test_unit_recall_opt_in.py"
```

Pass condition: exit 0.

## 8. Out of scope

- File inputs, media next to the reference, rubrics and agent grades in the history (S13C).
- Errors of an audio grader on a recording (S16A).
- Progress charts (S10C).
