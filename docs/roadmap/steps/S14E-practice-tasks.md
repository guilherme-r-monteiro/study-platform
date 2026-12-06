# S14E: Practice tasks and metric series

Wave 11. Model class: low-budget implementer (one item type, one table and one chart). Size: M. Slice: 14.

## 1. Goal

Add the built-in item type `practice-task@1`: a task with instructions, named metrics with units and target values. In each session the learner records a value per metric. The platform stores the values, and shows each metric as a time series against its target in the Progress section.
Example: a typing task with the metrics "speed" (words per minute, target 60, higher is better) and "errors" (count, target 2, lower is better).

- System requirements delivered: `SYS_STUDY_PracticeTask`, `SYS_STUDY_MetricSeries`.
- Acceptance scenarios moved forward: `VAL_STUDY_PracticeWithFeedback`, `VAL_STUDY_ProgressOverTime`.

## 2. Depends on

| Step | What it gives |
|---|---|
| S09A | The input recorder with contexts, `get_input_history` |
| S10C | The Progress section (`#/progress`) and its chart module, which this step extends with one chart kind |
| Earlier, through these | S07B (`submit_input`, sessions), S07D (item view and frame host use), S02E (the built-in item type pattern) |

## 3. Architecture slice

Components: `CMP_BuiltinItemTypes`, `CMP_InputRecorder`, `CMP_Progress`, `CMP_TrackingViews`, `CMP_InputViews`.
Read first: [plan-and-time.md §6](../../architecture/plan-and-time.md#6-progress-values), [data-model.md §2.3](../../architecture/data-model.md) (`metric_value`), the [README §8.1 interface ledger](../README.md#81-interface-ledger).

### 3.1 Item type `practice-task@1`

Plugin folder `plugins/builtin/practice-task/`, version `1.0.0`, contract `item-type@1`, license `Apache-2.0`, `needs` `{"devices": [], "services": []}`, `kind_fields` `{"grade": {"recipe": "metrics"}, "thresholds": {"fail_below": 0.5, "pass_at": 1.0}, "self_rated": false, "context": "practice"}`.

| Schema | Content |
|---|---|
| Body | `{"instructions": string (Markdown, required), "minutes": integer 1 to 240 (required), "metrics": [{"name": string matching `^[a-z][a-z0-9_]{0,31}$`, "label": string, "unit": string, "target": number, "direction": "higher" or "lower"}] (1 to 8, names unique)}` |
| Answer | `{}` (the targets are in the body) |
| Input | `{"values": {metric name: number} (each metric of the body, required), "notes"?: string up to 2000 chars}` |

- Grade: new recipe `metrics` (`organon/engine/grade/metrics.py`, added to `Recipe`): a metric meets its target when `value >= target` (`higher`) or `value <= target` (`lower`); score = metrics that meet their target ÷ metrics. Feedback: one line per metric, `"<label>: <value> <unit> (target <target> <unit>) ✔"` or `✘`.
- Context: the inputs of a practice task have the context `practice`. A practice input does not change the FSRS schedule and does not enter the score per week (S10B counts only `test`). The session builder does not put practice tasks in Today; the Practice section lists them.
- Storage (`SYS_STUDY_PracticeTask`): `submit_input` writes the input as usual and one `metric_value` row per metric: `input_id`, `metric` (the name), `value`, `unit`. Inputs are never updated.
- View: the instructions, a timer that counts up from the start (shown only), one number field per metric with its label and unit (`data-testid="metric-<name>"`, `inputmode="decimal"`), the notes field, "Submit" (`data-testid="practice-submit"`).

### 3.2 Operations

| Operation | Who | Input | Output |
|---|---|---|---|
| `list_practice_tasks` | W | `{"subject_id", "path_id"}` | `{"tasks": [{"item_id", "unit_id", "title": <first line of instructions>, "minutes", "metrics": [{"name", "label", "unit", "target", "direction"}], "last_at": time or null}]}` |
| `start_practice` | W | `{"subject_id", "path_id", "item_id"}` | `{"session_id", "item": session_item}`: opens a session of kind `practice` with this one item (context `practice`) |
| `get_metric_series` | A, W | `{"subject_id", "item_id"}` | `{"metrics": [{"name", "label", "unit", "target", "direction", "points": [{"at", "session_id", "input_id", "value"}]}]}`; points in time order (`SYS_STUDY_MetricSeries`) |

`get_metric_series` is a query over `metric_value` joined to `input`; no value is typed by hand (`SYS_STUDY_ProgressFromRecords`).

### 3.3 Views

| View | Content |
|---|---|
| Practice (`#/practice`) | The list of practice tasks of the active path (`data-testid="practice-task-<item_id>"`), each with its metrics, its targets and the date of the last session; a "Start" button that calls `start_practice` and opens the item view of the task |
| Progress (`#/progress`) | A new block "Practice metrics": per task and per metric, an SVG line chart of the points with a dashed line at the target, the axis label with the unit, and a table of the same values under the chart for screen readers (`data-testid="metric-chart-<item_id>-<name>"`, `data-testid="metric-table-<item_id>-<name>"`). The chart is as wide as its box and scrolls sideways when it has more than 30 points on a phone |

### 3.4 Table (migration `1440_metric_value.sql`, next free number)

| Table | Columns |
|---|---|
| `metric_value` | `input_id TEXT NOT NULL REFERENCES input(id)`, `metric TEXT NOT NULL`, `value REAL NOT NULL`, `unit TEXT NOT NULL`, `PRIMARY KEY (input_id, metric)` |

### 3.5 Must not change

The S10B score per week (practice inputs stay out), the scheduler, the other plugins, `submit_input` shape, `tools/verify/`, `tests/fixtures/corpus/`, `pscpp/`, `testes/`.

## 4. Frameworks and libraries

No new package. SVG charts in plain JavaScript in the S10C chart module.

## 5. Files to create or change

```text
plugins/builtin/practice-task/plugin.json  schemas/{body,answer,input}.schema.json  frame/{index.html,main.js}  fixtures/grade/*.json  fixtures/bodies/*.json  README.md
organon/engine/grade/metrics.py
organon/engine/grade/recipes.py              add METRICS
organon/store/migrations/1440_metric_value.sql
organon/engine/recorder.py                   metric_value rows for practice-task inputs
organon/ops/practice.py                      list_practice_tasks, start_practice, get_metric_series
organon/web/static/js/sections/practice.js
organon/web/static/js/sections/progress.js   practice metrics block
tests/unit/grade/test_metrics.py
tests/integration/test_practice_tasks.py
tests/e2e/test_practice_views.py
```

Grade fixtures: all targets met 1.0; one of two met 0.5; a `lower` metric at its target counts as met.

## 6. Tests to write first

| Test | Proves |
|---|---|
| `test_metrics.py::test_higher_and_lower` | `speed` 62 ≥ 60 and `errors` 3 > 2 give 0.5 |
| `test_metrics.py::test_at_target_meets` | A value equal to the target meets it in both directions |
| `test_practice_tasks.py::test_values_stored_per_metric` | One input gives two `metric_value` rows with units |
| `test_practice_tasks.py::test_practice_does_not_change_schedule` | `item_schedule` of the task has no row after a practice input |
| `test_practice_tasks.py::test_series_in_time_order` | Three sessions on three days give three points per metric, oldest first |
| `test_practice_tasks.py::test_practice_not_in_weekly_score` | `get_progress` weeks count no practice input |
| `test_practice_tasks.py::test_missing_metric_rejected` | An input without `errors` gives 422 with the field `content.values.errors` |
| `test_practice_views.py::test_chart_has_target_line` | The SVG has one path for the points and one dashed line at the target |

## 7. VALs

Setup: [protocol §3](../verification-protocol.md#3-setup-from-a-clean-clone) with `STEP=S14E`, `serve.sh start`, then SEED_SUBJECT, SEED_CORPUS and SEED_PATH of [protocol §7.3](../verification-protocol.md#73-seeds). Then:

```bash
cat > "$WORK/s14e-seed.json" <<'JSON'
{"steps": [
  {"op": "add_items", "body": {"subject_id": "${subject}", "path_id": "${path}", "items": [
    {"type": "practice-task@1", "unit_id": "${leaf1}", "body": {"instructions": "Lea en voz alta el primer párrafo.\n\nCuente las palabras por minuto y los errores.", "minutes": 10,
      "metrics": [{"name": "speed", "label": "Velocidad", "unit": "wpm", "target": 120, "direction": "higher"}, {"name": "errors", "label": "Errores", "unit": "count", "target": 2, "direction": "lower"}]},
     "answer": {}, "citations": [{"passage_id": "${p1}", "quote": "En un lugar de la Mancha"}]}]},
   "save": {"task": ".item_ids[0]"}}
]}
JSON
apiseq.py "$WORK/s14e-seed.json" --vars "$EVIDENCE/vars.json"
practice_day() { # $1 time, $2 speed, $3 errors, $4 name
  printf '%s' "{\"steps\": [
    {\"op\": \"_test/clock\", \"body\": {\"now\": \"$1\"}},
    {\"op\": \"start_practice\", \"body\": {\"subject_id\": \"\${subject}\", \"path_id\": \"\${path}\", \"item_id\": \"\${task}\"}, \"save\": {\"psession\": \".session_id\"}, \"expect\": \".item.context == \\\"practice\\\"\"},
    {\"op\": \"submit_input\", \"body\": {\"subject_id\": \"\${subject}\", \"session_id\": \"\${psession}\", \"item_id\": \"\${task}\", \"context\": \"practice\", \"content\": {\"values\": {\"speed\": $2, \"errors\": $3}}, \"started_at\": \"$1\", \"seconds\": 600}, \"save\": {\"$4\": \".grade.score\"}}
  ]}" > "$WORK/$4.json"
  apiseq.py "$WORK/$4.json" --vars "$EVIDENCE/vars.json"
}
export -f practice_day
```

```gherkin
Scenario: VAL_DEV_S14E_1 Each practice session stores the value of each metric
  # covers: SYS_STUDY_PracticeTask
  Given a practice task with the metrics speed (target 120 wpm, higher) and errors (target 2, lower)
  When the learner records three sessions on three weeks
  Then each input has one stored value per metric with its unit, the scores follow the targets, and the schedule has no row for the task
```

```bash
run_val.sh VAL_DEV_S14E_1.1 -- "practice_day 2026-12-07T19:00:00-03:00 95 6 w1 && practice_day 2026-12-14T19:00:00-03:00 110 3 w2 && practice_day 2026-12-21T19:00:00-03:00 125 2 w3"
run_val.sh VAL_DEV_S14E_1.2 -- "jq -e '.w1 == 0 and .w2 == 0 and .w3 == 1' $EVIDENCE/vars.json"
run_val.sh VAL_DEV_S14E_1.3 -- "S=\$(jq -r .subject $EVIDENCE/vars.json); T=\$(jq -r .task $EVIDENCE/vars.json); python -c \"import sqlite3,sys; c=sqlite3.connect(sys.argv[1]); n=c.execute('select count(*) from metric_value m join input i on i.id=m.input_id where i.item_id=?',(sys.argv[2],)).fetchone()[0]; assert n==6, n; assert c.execute('select count(*) from item_schedule where item_id=?',(sys.argv[2],)).fetchone()[0]==0; assert set(r[0] for r in c.execute('select distinct unit from metric_value'))=={'wpm','count'}\" $ORGANON_HOME/subjects/\$S/subject.sqlite \$T"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S14E_2 The API returns each metric as a time series with its target
  # covers: SYS_STUDY_MetricSeries
  Given the three practice sessions
  When the agent or the web interface reads the metric series
  Then each metric has three points in time order with the recorded values and its target
```

```bash
cat > "$WORK/s14e-series.json" <<'JSON'
{"steps": [
  {"op": "get_metric_series", "body": {"subject_id": "${subject}", "item_id": "${task}"},
   "expect": "([.metrics[] | select(.name == \"speed\") | [.points[].value]] == [[95, 110, 125]]) and ([.metrics[] | select(.name == \"errors\") | .target] == [2]) and (.metrics | all(.points | map(.at) | . == sort))"}
]}
JSON
run_val.sh VAL_DEV_S14E_2 -- "apiseq.py $WORK/s14e-series.json --vars $EVIDENCE/vars.json"
```

Pass condition: exit 0.

```gherkin
Scenario: VAL_DEV_S14E_3 The learner records a session in the browser and sees the series against the target
  # covers: SYS_STUDY_PracticeTask, SYS_STUDY_MetricSeries
  Given the practice task in the Practice section
  When the learner starts it, types the values with touch and submits on each profile
  Then the feedback names each metric, and the Progress section shows a chart and a table per metric with the target
```

```bash
run_val.sh VAL_DEV_S14E_3.1 -- "browse.py --val VAL_DEV_S14E_3 --do 'goto:/#/practice' --do \"expect-visible:[data-testid=practice-task-$(jq -r .task $EVIDENCE/vars.json)]\" --do \"tap:[data-testid=practice-task-$(jq -r .task $EVIDENCE/vars.json)] >> text=Start\" --do 'frame:iframe' --do 'tap:[data-testid=metric-speed]' --do 'fill:[data-testid=metric-speed]=130' --do 'fill:[data-testid=metric-errors]=1' --do 'tap:[data-testid=practice-submit]' --do 'frame:main' --do 'expect-text:[data-testid=feedback]=Velocidad' --do check:fits-width --do check:touch-targets --do check:axe --do check:no-external --do check:console-clean --do shot:practice"
run_val.sh VAL_DEV_S14E_3.2 -- "browse.py --val VAL_DEV_S14E_3 --do 'goto:/#/progress' --do \"expect-visible:[data-testid=metric-chart-$(jq -r .task $EVIDENCE/vars.json)-speed]\" --do \"expect-count:[data-testid=metric-table-$(jq -r .task $EVIDENCE/vars.json)-speed] tbody tr=7\" --do \"eval:document.querySelectorAll('[data-testid=metric-chart-$(jq -r .task $EVIDENCE/vars.json)-speed] [data-target-line]').length=1\" --do check:fits-width --do check:touch-targets --do check:axe --do check:no-external --do check:console-clean --do shot:metrics"
```

Pass condition: both commands exit 0. Command 1 adds one session per profile (4 sessions), so the speed table of command 2 has 3 + 4 = 7 rows. The target line of each chart has the attribute `data-target-line`.

```gherkin
Scenario: VAL_DEV_S14E_4 Practice inputs stay out of the weekly test score, and the tests pass
  # covers: SYS_STUDY_PracticeTask
  Given the practice sessions
  When the verifier reads the progress of the path and runs the tests
  Then no week counts a practice input and no test fails
```

```bash
cat > "$WORK/s14e-progress.json" <<'JSON'
{"steps": [{"op": "get_progress", "body": {"subject_id": "${subject}", "path_id": "${path}"}, "expect": "[.parts[].weeks[].answered] | add // 0 | . == 0"}]}
JSON
run_val.sh VAL_DEV_S14E_4.1 -- "apiseq.py $WORK/s14e-progress.json --vars $EVIDENCE/vars.json"
run_val.sh VAL_DEV_S14E_4.2 -- "organon plugin check plugins/builtin/practice-task > $EVIDENCE/check-pt.json; jq -e '.checks | all(.status == \"passed\")' $EVIDENCE/check-pt.json"
run_val.sh VAL_DEV_S14E_4.3 -- "python -m pytest -q tests testes"
```

Pass condition: each command exits 0. The seed has no `test` input, so every week has 0 answered.

After the last VAL: `serve.sh stop`.

## 8. Out of scope

- Automatic metrics from a device (for example a MIDI timing score); an audio grader (S16A) can feed a metric later.
- Practice tasks in the planner estimates beyond the S11A default (the minutes of the task).
- Goals per metric that change over time; the target is one value per task version.
