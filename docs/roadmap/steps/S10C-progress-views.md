# S10C: Progress section and time details view

Wave 10. Model class: low-budget implementer (charts over existing operations). Size: M. Slice: 10.

## 1. Goal

Show the progress values and the study time in the browser: the score per week of each part of the path, the predicted retention today and at the deadline, the calibration, the weak points of the path, and the time details (target and actual minutes per day).
Make the web shell send the heartbeats of the active time.

- System requirements delivered: `SYS_STUDY_ProgressSeries`, `SYS_STUDY_Calibration`, `SYS_STUDY_PredictedRetention`, `SYS_STUDY_WeakPoints` (path view), `SYS_STUDY_TimeDetails` (view), `SYS_STUDY_ActiveTime` (heartbeats of the page).
- Acceptance scenarios moved forward: `VAL_STUDY_ProgressOverTime`, `VAL_STUDY_ShortfallRestructures` (time details part).

## 2. Depends on

| Step | What it gives |
|---|---|
| S10A | `post_activity`, `get_time_details`, the idle rule |
| S10B | `get_progress` |
| S07D | The shell sections, the render pipeline, the item frames and their `activity` messages |
| S09A (through S10B) | `get_weak_points` |

## 3. Architecture slice

Components: `CMP_TrackingViews` (Progress, time details), `CMP_WebShell` (heartbeat).
Read first: [web-interface.md §2](../../architecture/web-interface.md), [plan-and-time.md §2 and §6](../../architecture/plan-and-time.md), the approved mockups `docs/design/progress.html` and `docs/design/plan.html` (D0), the design-system chart components of D0.

### 3.1 Modules and behavior

| Module | Route | Behavior |
|---|---|---|
| `organon/web/static/js/heartbeat.js` | none | `startHeartbeat({subjectId, getSessionId})`, started by the shell. It notes the last act of the learner: `pointerdown`, `keydown`, `scroll`, `input` on the page; a playing `audio` or `video` element; an `activity` message from a frame (the frame host calls `heartbeat.noteActivity()`); the `onActivity` of the Listen player (S08C). Each 30 s, when `document.visibilityState === "visible"` and an act happened in the last 30 s, it sends `post_activity` with the kind of the last act (`input`, `scroll`, `playback` or `frame`). It sends nothing while the page is hidden. It counts the sent heartbeats in `document.body.dataset.beats` (a test hook) |
| `organon/web/static/js/sections/progress.js` | `#/progress` | For the active path: per part (path first, then parents, then units, each part a collapsible block): a chart of the score per week (SVG bars, 0 to 100%, one bar per week label) with a data table under it; the predicted retention today and at the deadline as percentages (the deadline value only when the path has one); the calibration as two rows "Sure: <c> of <a> correct (<p>%)" and "Not sure: ..."; and, for the path part, the top 5 weak points with links to the item history |
| `organon/web/static/js/sections/time.js` | `#/plan/time` | A period select (last 14, 30 or 90 days, ending yesterday) and, per day, the target and the actual minutes as a table and as paired bars. A total row with the means. The Plan section of S11C links to it |
| `organon/web/static/js/charts.js` | none | `barChart(container, {labels, series, max, unit})`: SVG with `role="img"` and an `aria-label` that states the values; each chart has the data table next to it |
| `organon/web/static/css/tracking.css` | none | Layout from the design tokens; charts scroll sideways in their own box when wider than the screen |

Numbers: score and retention as percentages with one decimal (`66.7%`); minutes with one decimal (`15.0`). Every number on these pages comes from one operation response; the page computes only the format and the means of the time table.

`data-testid` values: `progress-part`, `progress-week-table`, `progress-retention-today`, `progress-retention-deadline`, `progress-calibration-sure`, `progress-calibration-not-sure`, `progress-weak`, `time-period`, `time-row`, `time-mean`.

### 3.2 Operations used

`get_progress`, `get_weak_points`, `get_time_details`, `post_activity`. No new operation.

### 3.3 Must not change

The server code and the operations, `pscpp/`, `painel/`, `tools/verify/`, `tests/fixtures/corpus/`.

## 4. Frameworks and libraries

No new library: SVG by hand ([decision 0019](../../decisions/0019-web-stack.md)). Tests: playwright 1.65.3, pytest 9.2.0.

## 5. Files to create or change

```text
organon/web/static/js/heartbeat.js  organon/web/static/js/charts.js
organon/web/static/js/sections/progress.js  organon/web/static/js/sections/time.js
organon/web/static/js/shell.js (start the heartbeat)  organon/web/static/js/frame-host.js (noteActivity)
organon/web/static/js/player.js (onActivity to the heartbeat)
organon/web/static/css/tracking.css
tests/e2e/test_heartbeat.py  tests/e2e/test_progress_view.py  tests/e2e/test_time_view.py
```

## 6. Tests to write first

| Test | Proves |
|---|---|
| `test_heartbeat.py::test_acts_send_beats_each_30s` | With a fake clock in the page (`page.clock` of Playwright), clicks during 90 s give 3 beats |
| `test_heartbeat.py::test_no_beat_without_act` | 90 s without an act give 0 beats |
| `test_heartbeat.py::test_hidden_page_sends_nothing` | A hidden page with acts gives 0 beats |
| `test_heartbeat.py::test_playback_counts` | A playing media element without other acts gives beats of kind `playback` |
| `test_progress_view.py::test_parts_and_weeks_from_response` | A stubbed `get_progress` response shows its weeks and percentages |
| `test_progress_view.py::test_deadline_value_only_with_deadline` | Without a deadline, no deadline value shows |
| `test_time_view.py::test_period_select_changes_request` | Choosing 30 days asks for a period of 30 days |

## 7. VALs

Setup: [protocol §3](../verification-protocol.md#3-setup-from-a-clean-clone) with `STEP=S10C`, `serve.sh start`, then SEED_SUBJECT, SEED_CORPUS, SEED_PATH, SEED_ITEMS, SEED_SESSION, SEED_TODAY, the helper `$WORK/post.sh` of [S09A](S09A-inputs-and-flags.md#7-vals), `SEED_TIME_14x15` of [S10A](S10A-time-tracker.md#7-vals) (`python $WORK/seed_time.py`), then `$WORK/post.sh _test/clock '{"now": "2026-12-15T09:00:00-03:00"}'`.

```gherkin
Scenario: VAL_DEV_S10C_1 The time details show the target and the actual minutes per day
  # covers: SYS_STUDY_TimeDetails
  Given 14 days of 15 minutes against a target of 30 minutes
  When the learner opens the time details for the last 14 days
  Then there are 14 rows, each with the target 30 and the actual 15.0, and the means are 30.0 and 15.0
```

```bash
run_val.sh VAL_DEV_S10C_1 -- "browse.py --val VAL_DEV_S10C_1 --do goto:/#/plan/time --do 'expect-count:[data-testid=time-row]=14' --do 'eval:[...document.querySelectorAll(\"[data-testid=time-row]\")].every(r=>r.textContent.includes(\"30\") && r.textContent.includes(\"15.0\"))=true' --do 'expect-text:[data-testid=time-mean]=15.0' --do check:fits-width --do check:touch-targets --do check:axe --do check:no-external --do check:console-clean --do shot:time-details"
```

Pass condition: exit 0 on all four profiles.

```gherkin
Scenario: VAL_DEV_S10C_2 The progress page shows the score per week for each part, the retention and the calibration
  # covers: SYS_STUDY_ProgressSeries, SYS_STUDY_PredictedRetention, SYS_STUDY_Calibration, SYS_STUDY_WeakPoints
  Given the test answers on three weeks of SEED_TESTS_3W and a deadline
  When the learner opens the progress page
  Then the path part shows 2026-W50 50.0%, 2026-W51 100.0% and 2026-W52 66.7%
  And it shows the retention today and at the deadline
  And it shows "Sure: 4 of 5" and "Not sure: 1 of 2"
  And the weak points list at least one item
```

```bash
run_val.sh VAL_DEV_S10C_2.1 -- "python $WORK/seed_tests.py"
run_val.sh VAL_DEV_S10C_2.2 -- "S=\$(jq -r .subject $EVIDENCE/vars.json); A=\$(jq -r .path $EVIDENCE/vars.json); $WORK/post.sh update_path_settings \"{\\\"subject_id\\\": \\\"\$S\\\", \\\"path_id\\\": \\\"\$A\\\", \\\"deadline\\\": \\\"2027-03-01\\\"}\" > /dev/null && $WORK/post.sh _test/clock '{\"now\": \"2026-12-22T09:00:00-03:00\"}' > /dev/null"
run_val.sh VAL_DEV_S10C_2.3 -- "browse.py --val VAL_DEV_S10C_2 --do goto:/#/progress --do 'expect-text:[data-testid=progress-part] >> nth=0 >> [data-testid=progress-week-table]=2026-W50' --do 'eval:(()=>{const t=document.querySelector(\"[data-testid=progress-part] [data-testid=progress-week-table]\").textContent;return t.includes(\"50.0%\")&&t.includes(\"100.0%\")&&t.includes(\"66.7%\")&&t.includes(\"2026-W52\")})()=true' --do 'expect-visible:[data-testid=progress-retention-today] >> nth=0' --do 'expect-visible:[data-testid=progress-retention-deadline] >> nth=0' --do 'expect-text:[data-testid=progress-calibration-sure] >> nth=0=4 of 5' --do 'expect-text:[data-testid=progress-calibration-not-sure] >> nth=0=1 of 2' --do 'expect-visible:[data-testid=progress-weak] a' --do check:fits-width --do check:touch-targets --do check:axe --do check:no-external --do check:console-clean --do shot:progress"
```

Pass condition: each command exits 0 (all four profiles in command 3).

```gherkin
Scenario: VAL_DEV_S10C_3 The page sends heartbeats while the learner acts, and none while it is hidden
  # covers: SYS_STUDY_ActiveTime
  Given the Today page is open
  When the learner taps the page each 10 s for 70 s
  Then the page has sent at least 2 heartbeats and the actual minutes of today are more than 0
  When the page becomes hidden and the learner keeps acting for 65 s
  Then the page sends no more heartbeat
```

The VAL uses the real clock, because each heartbeat takes the time of the server and a fixed clock gives every heartbeat the same time:

```bash
$WORK/post.sh _test/clock_reset '{}' > /dev/null
D=$(date +%F); S=$(jq -r .subject $EVIDENCE/vars.json); A=$(jq -r .path $EVIDENCE/vars.json)
run_val.sh VAL_DEV_S10C_3 -- "browse.py --val VAL_DEV_S10C_3 --profiles desktop,pixel7 --do goto:/#/today --do 'tap:body' --do wait-ms:10000 --do 'tap:body' --do wait-ms:10000 --do 'tap:body' --do wait-ms:10000 --do 'tap:body' --do wait-ms:10000 --do 'tap:body' --do wait-ms:10000 --do 'tap:body' --do wait-ms:10000 --do 'tap:body' --do wait-ms:2000 --do 'eval:Number(document.body.dataset.beats)>=2=true' --do 'api:get_time_details={\"subject_id\": \"$S\", \"path_id\": \"$A\", \"from\": \"$D\", \"to\": \"$D\"}' --do 'expect-api:.days[0].actual_minutes > 0' --do 'eval:(()=>{window.__b=Number(document.body.dataset.beats);Object.defineProperty(document,\"visibilityState\",{value:\"hidden\",configurable:true});Object.defineProperty(document,\"hidden\",{value:true,configurable:true});document.dispatchEvent(new Event(\"visibilitychange\"));return true})()=true' --do 'eval:(()=>{for(let i=0;i<5;i++)document.body.dispatchEvent(new PointerEvent(\"pointerdown\",{bubbles:true}));return true})()=true' --do wait-ms:65000 --do 'eval:Number(document.body.dataset.beats)===window.__b=true' --do shot:heartbeat"
```

Pass condition: exit 0 on both profiles.

```gherkin
Scenario: VAL_DEV_S10C_4 The e2e tests pass
  # covers: SYS_STUDY_ActiveTime, SYS_STUDY_ProgressSeries, SYS_STUDY_TimeDetails
  Given the clean clone
  When the verifier runs the e2e tests of the step
  Then no test fails
```

```bash
run_val.sh VAL_DEV_S10C_4 -- "python -m pytest -q tests/e2e/test_heartbeat.py tests/e2e/test_progress_view.py tests/e2e/test_time_view.py"
```

Pass condition: exit 0.

After the last VAL: `serve.sh stop`.

## 8. Out of scope

- The roadmap and the deadline warning of the Plan section (S11C).
- Metric series of practice tasks (S14E).
- Agent grades in the progress values (they never count).
