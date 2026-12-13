# S11A: Planner: estimates, simulation, retention, new work, backlog, balance, deadline need

Wave 10. Model class: strong model (a simulation and a search over retention values; many later views read its numbers). Size: L. Slice: 11.

## 1. Goal

Build the planner of [plan-and-time.md](../../architecture/plan-and-time.md) §3 to §5 as pure functions, store each plan in `plan_day`, and expose it through `get_roadmap`.
The planner fits the roadmap to the time that the learner really has, chooses the desired retention from that time, sets the new work per day, orders a backlog, balances the load and computes the daily minutes that a deadline needs.

- System requirements delivered: `SYS_STUDY_TaskEstimates`, `SYS_STUDY_RoadmapFit`, `SYS_STUDY_RetentionFromBudget`, `SYS_STUDY_NewContentFromCapacity`, `SYS_STUDY_BacklogOrder`, `SYS_STUDY_LoadBalance`, `SYS_STUDY_DeadlineNeed`.
- Acceptance scenarios moved forward: `VAL_STUDY_ShortfallRestructures`, `VAL_STUDY_DeadlineWarning` (server part; S11C shows them).

## 2. Depends on

| Step | What it gives |
|---|---|
| S10A | `post_activity`, active seconds per day (`organon/time/active.py: active_seconds(heartbeats, idle_s=120) -> int`), `get_time_details` |
| S09B | Unit FSRS states (`unit_schedule`) and recall durations for the unit recall estimate |
| S07B (through S10A) | `item_schedule`, `input`, `session`, `prepared_session`, `get_today`, `submit_input`, `_test/prebuild` |
| S07A (through S09B) | `organon/engine/scheduler.py`: `review`, `retrievability`, `CardState` |
| S06A (through S07B) | `path`, `path_unit`, `time_target`, `put_path` (a new version can add a deadline) |

## 3. Architecture slice

Component: `CMP_Planner` ([components-and-allocation.md](../../architecture/components-and-allocation.md)). Decision: [0021](../../decisions/0021-plan-from-measured-time-and-simulation.md); parameters note: [0024](../../decisions/0024-large-packages-on-demand.md).

```mermaid
flowchart TB
    rows[Rows: time_target, activity, input, item_schedule, unit_schedule, path_unit] --> load[service.load_inputs: one PlanInputs value]
    load --> est[estimates.estimate_tasks]
    load --> avail[available.available_minutes]
    est --> ret[retention.choose_retention: simulate 0.80 to 0.95]
    avail --> ret
    ret --> newc[capacity.new_work_per_day]
    newc --> fill[fill.fill_days: due work, backlog order, load balance, new work]
    fill --> need[deadline.need_minutes]
    need --> store[service: write plan_day rows; return the roadmap]
```

### 3.1 Modules and their public interfaces

All modules under `organon/planner/` except `service.py` are pure: no database, no clock, no file access. `service.py` reads the rows, calls them with `organon.clock.now()`, and writes `plan_day`.

| Module | Public interface |
|---|---|
| `organon/planner/model.py` | Frozen dataclasses: `PlanInputs(today: date, horizon_days: int = 60, roadmap_days: int = 14, targets: dict[date, int], actual_minutes_14d: list[float], items: list[PlannedCard], units: list[PlannedCard], new_units: list[NewUnit], new_items: list[NewItem], deadline: date or None, retention_set_by_learner: float or None, estimates: Estimates)`; `PlannedCard(ref_id, kind: TaskKind, unit_id, card: CardState or None, due: date)`; `NewUnit(unit_id, words: int, seconds: int, items: int)`; `NewItem(item_id, unit_id)`; `Estimates(review_s: dict[str, float], recall_min: float, words_per_minute: float, first_input_s: float, sources: dict[str, EstimateSource])`; `PlannedTask(task_kind: TaskKind, ref_id, unit_id, minutes: float, reason: dict)`; `PlanDay(day: date, available_minutes: float, planned_minutes: float, tasks: list[PlannedTask])`; `Roadmap(retention, extra_minutes_next_retention, days: list[PlanDay], deadline: DeadlineInfo or None, param_note: ParamNote or None)` |
| `organon/planner/model.py` | `TaskKind(StrEnum)`: `item_review`, `unit_recall`, `new_unit`, `new_items`, `practice_task`. `EstimateSource(StrEnum)`: `default`, `measured` |
| `organon/planner/estimates.py` | Item review estimates are per item type (`type_id@major`). `estimate_tasks(review_seconds_by_type: dict[str, list[float]], recall_minutes_last3: list[float], reading_wpm_samples: list[float], first_input_seconds: list[float], defaults: EstimateDefaults) -> Estimates`. Median of measured values; default when the list is empty. Defaults: item review 20 s, unit recall 5 min, 200 words per minute, 40 s per new item ([plan-and-time.md §3](../../architecture/plan-and-time.md)) |
| `organon/planner/available.py` | `available_minutes(targets: dict[date, int], actual_minutes_14d: list[float]) -> dict[date, float]`. When `mean(actual) < mean(target)` over the 14 past days, each future target is scaled by `mean(actual) / mean(target)`; else the target stays (`SYS_STUDY_RoadmapFit`). Fewer than 14 past days: missing days count as 0 actual minutes only from the first `time_target.valid_from` |
| `organon/planner/simulate.py` | `simulate(cards: list[PlannedCard], new_per_day: NewWorkRate, retention: float, days: int, estimates: Estimates, today: date) -> list[float]` gives the expected review minutes per day. Expected-value simulation: each due card is reviewed on its due day; it passes with probability `R` (the retrievability at that day) and gets the next interval of rating 3, and fails with `1 - R` and gets the interval of rating 1; the two branches are kept as weights, not as random draws. A branch below weight 0.001 is dropped. It uses `organon.engine.scheduler.review` for the intervals. Same input gives the same output |
| `organon/planner/retention.py` | `choose_retention(inputs, available, new_minutes_per_day) -> RetentionChoice(retention: float, extra_minutes_next_retention: float or None)`. For each value 0.80 to 0.95 in steps of 0.01, the mean of `simulate` over 60 days must be at most `mean(available) - new_minutes_per_day`; keep the highest that fits, else 0.80. `extra_minutes_next_retention` = mean minutes at `retention + 0.01` minus mean minutes at `retention`; `None` at 0.95. A value set by the learner (`retention_set_by_learner`) wins and is returned as is (`SYS_STUDY_RetentionFromBudget`) |
| `organon/planner/capacity.py` | `new_work_per_day(inputs, available, retention) -> NewWorkRate(units: int, items: int)`: the largest rate (units 0 to 5, items 0 to 50) for which the simulated minutes of each of the next 30 days, new work included, stay within the available minutes of that day (`SYS_STUDY_NewContentFromCapacity`) |
| `organon/planner/fill.py` | `fill_days(inputs, available, retention, rate) -> list[PlanDay]` for `roadmap_days` days. Order inside one day: due reviews, then due unit recalls, then new items, then new units. When due work needs more minutes than the day has, the due tasks are sorted by predicted retention at that day, lowest first, and the tasks that do not fit move to the next day (`SYS_STUDY_BacklogOrder`). Each simulated next due date is placed on the day of the FSRS fuzz range (the range that the `fsrs` library uses for the interval) with the lowest `planned / available` ratio; ties go to the earliest day (`SYS_STUDY_LoadBalance`) |
| `organon/planner/deadline.py` | `need_minutes(inputs, estimates, retention, today) -> float`: (minutes of the remaining new units and new items + simulated review minutes from today to the deadline) / days left (`SYS_STUDY_DeadlineNeed`). `DeadlineInfo(date, need_minutes, actual_mean_minutes, warning = actual_mean_minutes < need_minutes)` |
| `organon/planner/param_note.py` | `param_note(review_count: int, min_reviews: int, optimizer_available: bool) -> ParamNote or None`: a note when `review_count >= min_reviews` and the optimizer does not import: `{"reason": "optimizer_not_installed", "review_count", "install_command": "pip install -e \".[optimizer]\""}` ([decision 0024](../../decisions/0024-large-packages-on-demand.md)) |
| `organon/planner/service.py` | `build_roadmap(conn, path_id, now) -> Roadmap`: loads the rows, runs the pure functions, deletes the earlier `plan_day` rows of the path and writes the new ones in one transaction. `optimizer_available()` tries `import fsrs.optimizer` (the import of the extra) and returns a bool. `min_reviews` comes from `Settings.fsrs_min_reviews` (env `ORGANON_FSRS_MIN_REVIEWS`, default 1000) |
| `organon/ops/planner.py` | The operation `get_roadmap` |

### 3.2 Operation

| Operation | Who | Writes | Input | Output |
|---|---|---|---|---|
| `get_roadmap` | W, A | yes (plan rows only) | `{"subject_id": str, "path_id": str}` | The ledger shape of [README §8.1](../README.md#81-interface-ledger): `{"computed_at", "retention", "extra_minutes_next_retention", "days": [{"day", "available_minutes", "planned_minutes", "tasks": [{"task_kind", "ref_id", "unit_id", "minutes", "reason"}]}], "deadline": null or {"date", "need_minutes", "actual_mean_minutes", "warning"}, "param_note": null or {"reason", "review_count", "install_command"}}` |

Rules of the output:

- `days` has 14 entries, from today (`organon.clock.now()` in the path time zone) on.
- Minutes are rounded to 0.1 in the output; the functions keep full precision.
- `reason` of each task holds the numbers that made it: `{"estimate_source": "default" or "measured", "estimate_minutes", "predicted_retention"` (review tasks), `"due"` and `"item_type"` (item review tasks), `"moved_from"` (a backlog task that moved), `"fuzz_range": [first day, last day]` (a balanced task)`}`.
- `deadline` is `null` when the path has no deadline. The output never has a "behind" message without a deadline.
- The same rows and the same clock give the same `days` and `deadline` (no random value, no time other than the clock).
- Errors: `unknown_subject`, `unknown_path` (404).

### 3.3 Table (migration `1100_plan_day.sql`, next free number)

`plan_day` as [data-model.md §2.3](../../architecture/data-model.md): `path_id TEXT`, `computed_at TEXT`, `day TEXT`, `ordinal INTEGER`, `task_kind TEXT CHECK (task_kind IN ('item_review','unit_recall','new_unit','new_items','practice_task'))`, `ref_id TEXT`, `minutes REAL`, `reason_json TEXT`; primary key `(path_id, day, ordinal)`.

### 3.4 Must not change

`organon/engine/scheduler.py` (S07A), `organon/time/` (S10A), the session builder (S07B), `pscpp/agenda.py` and every file of the existing installation, `tools/verify/`, `tests/fixtures/corpus/`.
The session builder keeps its own order of due items (S07B).

## 4. Frameworks and libraries

Python 3.12, fsrs 6.3.4 (through `organon/engine/scheduler.py` only), pydantic 2.14.4. No new package. The planner never imports `torch`; `optimizer_available()` only tries the import.

## 5. Files to create or change

```text
organon/planner/__init__.py  model.py  estimates.py  available.py  simulate.py
organon/planner/retention.py  capacity.py  fill.py  deadline.py  param_note.py  service.py
organon/ops/planner.py
organon/store/migrations/1100_plan_day.sql
organon/settings.py                     add fsrs_min_reviews (ORGANON_FSRS_MIN_REVIEWS, default 1000)
tests/unit/planner/test_estimates.py  test_available.py  test_simulate.py  test_retention.py
tests/unit/planner/test_capacity.py  test_backlog.py  test_load_balance.py  test_deadline.py  test_param_note.py
tests/integration/test_roadmap_api.py
```

## 6. Tests to write first

| Test | Proves |
|---|---|
| `test_estimates.py::test_defaults_before_data` | Empty lists give 20 s, 5 min, 200 words per minute and 40 s, each with source `default` |
| `test_estimates.py::test_median_of_measured_values` | Review seconds `[10, 30, 12]` give 12 s, source `measured` |
| `test_available.py::test_shortfall_scales_to_actual_mean` | 14 days of 15 actual minutes and a target of 30 give 15.0 for each future day |
| `test_available.py::test_no_scaling_when_actual_meets_target` | 14 days of 40 actual minutes and a target of 30 give 30.0 |
| `test_simulate.py::test_same_input_same_output` | Two calls give equal lists |
| `test_simulate.py::test_higher_retention_needs_more_minutes` | The mean at 0.95 is greater than the mean at 0.80 for a fixture of 200 cards |
| `test_retention.py::test_highest_retention_that_fits` | A fixture where 0.88 fits and 0.89 does not gives 0.88 and a positive `extra_minutes_next_retention` |
| `test_retention.py::test_learner_value_wins` | `retention_set_by_learner = 0.93` gives 0.93 |
| `test_capacity.py::test_new_work_keeps_minutes_in_budget` | For the chosen rate, each of the next 30 simulated days is within the available minutes; rate + 1 breaks one day |
| `test_backlog.py::test_lowest_predicted_retention_first` | A day with 30 due tasks and 5 available minutes keeps the tasks of lowest predicted retention and moves the rest to the next day with `moved_from` |
| `test_load_balance.py::test_due_date_goes_to_least_loaded_day_in_fuzz_range` | With days of ratio 0.9, 0.2 and 0.6 in the fuzz range, the task lands on the second day |
| `test_load_balance.py::test_tie_goes_to_earliest_day` | Equal ratios give the first day |
| `test_deadline.py::test_need_minutes` | 30 new units of 10 minutes, 60 days left and 0 review minutes give 5.0 minutes per day |
| `test_deadline.py::test_warning_when_actual_below_need` | actual 2.0, need 5.0 gives `warning = true` |
| `test_param_note.py::test_note_only_without_optimizer_and_enough_reviews` | Four cases of the two conditions; only one gives a note |
| `test_roadmap_api.py::test_roadmap_has_14_days_and_writes_plan_rows` | 14 entries; `plan_day` has one row per task |
| `test_roadmap_api.py::test_no_deadline_gives_null` | A path without a deadline gives `deadline = null` |
| `test_roadmap_api.py::test_same_records_same_plan` | Two calls with the same fixed clock give equal `days` |

## 7. VALs

Setup: [protocol §3](../verification-protocol.md#3-setup-from-a-clean-clone) with `STEP=S11A`, then `serve.sh start`.
Save SEED_SUBJECT, SEED_CORPUS, SEED_PATH and SEED_ITEMS of [protocol §7.3](../verification-protocol.md#73-seeds) to `$WORK/<seed>.json` and run them in this order with `apiseq.py $WORK/<seed>.json --vars $EVIDENCE/vars.json`.
SEED_PATH gives a target of 30 minutes on each weekday, valid from 2026-12-01, and no deadline.

Save this script as `$WORK/seed_time.py`. It sends heartbeats each 30 s, so `n` heartbeats in one day give `(n - 1) × 30` active seconds.

```python
import json, os, sys, urllib.request
from datetime import datetime, timedelta, timezone

BASE = f"http://127.0.0.1:{os.environ['ORGANON_PORT']}/api/v1/"
TZ = timezone(timedelta(hours=-3))

def call(op, body):
    req = urllib.request.Request(BASE + op, json.dumps(body).encode(), {"content-type": "application/json"})
    with urllib.request.urlopen(req) as r:
        return json.load(r)

subject = json.load(open(sys.argv[1]))["subject"]
start = datetime.fromisoformat(sys.argv[2]).replace(tzinfo=TZ)
days, minutes = int(sys.argv[3]), int(sys.argv[4])
for d in range(days):
    for k in range(minutes * 2 + 1):
        t = start + timedelta(days=d, seconds=30 * k)
        call("_test/clock", {"now": t.isoformat()})
        call("post_activity", {"subject_id": subject, "kind": "input"})
print("ok")
```

```gherkin
Scenario: VAL_DEV_S11A_1 A shortfall of study time restructures the roadmap without a warning
  # covers: SYS_STUDY_RoadmapFit, SYS_STUDY_NewContentFromCapacity
  Given a path with a target of 30 minutes per day and no deadline
  And the learner studied 15 minutes per day for the 14 days from 2026-12-01
  When the verifier reads the roadmap on 2026-12-15
  Then each of the 14 days has 15 available minutes and at most 15 planned minutes
  And the deadline part is null
```

```bash
run_val.sh VAL_DEV_S11A_1.1 -- "python $WORK/seed_time.py $EVIDENCE/vars.json 2026-12-01T08:00:00 14 15 | grep -qx ok"
run_val.sh VAL_DEV_S11A_1.2 -- "curl -sf -X POST -H 'content-type: application/json' -d '{\"now\": \"2026-12-15T07:00:00-03:00\"}' http://127.0.0.1:$ORGANON_PORT/api/v1/_test/clock > /dev/null"
run_val.sh VAL_DEV_S11A_1.3 -- "S=\$(jq -r .subject $EVIDENCE/vars.json); P=\$(jq -r .path $EVIDENCE/vars.json); curl -sf -X POST -H 'content-type: application/json' -d \"{\\\"subject_id\\\": \\\"\$S\\\", \\\"path_id\\\": \\\"\$P\\\"}\" http://127.0.0.1:$ORGANON_PORT/api/v1/get_roadmap > $EVIDENCE/roadmap1.json && jq -e '(.days | length == 14) and (.days | all(.available_minutes == 15)) and (.days | all(.planned_minutes <= 15)) and (.deadline == null)' $EVIDENCE/roadmap1.json"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S11A_2 The same records give the same plan
  # covers: SYS_STUDY_RoadmapFit, SYS_STUDY_LoadBalance
  Given the state of VAL_DEV_S11A_1 and the same clock
  When the verifier reads the roadmap a second time
  Then the days and the deadline part are equal to the first result
```

```bash
run_val.sh VAL_DEV_S11A_2 -- "S=\$(jq -r .subject $EVIDENCE/vars.json); P=\$(jq -r .path $EVIDENCE/vars.json); curl -sf -X POST -H 'content-type: application/json' -d \"{\\\"subject_id\\\": \\\"\$S\\\", \\\"path_id\\\": \\\"\$P\\\"}\" http://127.0.0.1:$ORGANON_PORT/api/v1/get_roadmap > $EVIDENCE/roadmap2.json && test \"\$(jq -cS '{days, deadline, retention}' $EVIDENCE/roadmap1.json)\" = \"\$(jq -cS '{days, deadline, retention}' $EVIDENCE/roadmap2.json)\""
```

Pass condition: exit 0.

```gherkin
Scenario: VAL_DEV_S11A_3 The retention comes from the budget and each task carries its numbers
  # covers: SYS_STUDY_RetentionFromBudget, SYS_STUDY_TaskEstimates
  Given the roadmap of VAL_DEV_S11A_1
  Then the retention is between 0.80 and 0.95
  And the extra minutes of the next retention value are a number, or null at 0.95
  And each task has an estimate source and an estimate in minutes
  And before any input the item review estimate is the default of 20 s
```

```bash
run_val.sh VAL_DEV_S11A_3 -- "jq -e '(.retention >= 0.80 and .retention <= 0.95) and ((.retention == 0.95 and .extra_minutes_next_retention == null) or (.extra_minutes_next_retention | type == \"number\")) and ([.days[].tasks[]] | length > 0) and ([.days[].tasks[] | .reason.estimate_source] | all(. == \"default\" or . == \"measured\")) and ([.days[].tasks[] | select(.task_kind == \"item_review\") | .reason] | all(.estimate_source == \"default\" and .estimate_minutes == 0.3 and (.item_type | type == \"string\")))' $EVIDENCE/roadmap1.json"
```

Pass condition: exit 0. The value 0.3 is 20 s rounded to 0.1 minutes.

```gherkin
Scenario: VAL_DEV_S11A_4 Measured times replace the default estimates
  # covers: SYS_STUDY_TaskEstimates
  Given the state of VAL_DEV_S11A_1
  When the learner answers three flashcards in a session with 10 s each
  Then each flashcard review task of the roadmap has the source measured and 0.2 minutes
```

Save this script as `$WORK/answer_flashcards.py`. It answers each item of the session with the input of its type (S02E: `flashcard@1` `{"rating": 3}`, `choice@1` `{"selected": [1]}`, `typed-answer@1` `{"text": "Mancha"}`) until three flashcards have an input of 10 s.

```python
import json, os, sys, urllib.request

BASE = f"http://127.0.0.1:{os.environ['ORGANON_PORT']}/api/v1/"
CONTENT = {"flashcard@1": {"rating": 3}, "choice@1": {"selected": [1]}, "typed-answer@1": {"text": "Mancha"}}

def call(op, body):
    req = urllib.request.Request(BASE + op, json.dumps(body).encode(), {"content-type": "application/json"})
    with urllib.request.urlopen(req) as r:
        return json.load(r)

v = json.load(open(sys.argv[1]))
call("_test/clock", {"now": "2026-12-15T08:00:00-03:00"})
call("_test/prebuild", {"subject_id": v["subject"], "path_id": v["path"]})
today = call("get_today", {"subject_id": v["subject"], "device": "computer"})
item, done = today["items"][0], 0
while item is not None and done < 3:
    out = call("submit_input", {"subject_id": v["subject"], "session_id": today["session_id"], "item_id": item["item_id"],
                                "context": item["context"], "content": CONTENT[item["type"]],
                                "started_at": "2026-12-15T08:00:00-03:00", "seconds": 10})
    done += item["type"] == "flashcard@1"
    item = out["next_item"]
assert done == 3, done
road = call("get_roadmap", {"subject_id": v["subject"], "path_id": v["path"]})
tasks = [t["reason"] for d in road["days"] for t in d["tasks"] if t["task_kind"] == "item_review" and t["reason"]["item_type"] == "flashcard@1"]
assert tasks and all(r["estimate_source"] == "measured" and r["estimate_minutes"] == 0.2 for r in tasks), tasks
print("ok")
```

```bash
run_val.sh VAL_DEV_S11A_4 -- "python $WORK/answer_flashcards.py $EVIDENCE/vars.json | grep -qx ok"
```

Pass condition: exit 0. The value 0.2 is 10 s rounded to 0.1 minutes.

```gherkin
Scenario: VAL_DEV_S11A_5 A deadline with too little time gives the warning and the needed minutes
  # covers: SYS_STUDY_DeadlineNeed
  Given a second subject with the same corpus and a path of 300 new items
  And a deadline 60 days after 2026-12-15
  And the learner studied 2 minutes per day for 14 days
  When the verifier reads the roadmap
  Then the deadline part has the warning, the actual mean of 2 minutes, and a need greater than the actual mean
```

```bash
run_val.sh VAL_DEV_S11A_5.1 -- "for s in seed_subject seed_corpus seed_path seed_items; do apiseq.py $WORK/\$s.json --vars $EVIDENCE/vars5.json || exit 1; done"
cat > "$WORK/bulk_items.py" <<'PY'
import json, os, sys, urllib.request
v = json.load(open(sys.argv[1]))
base = f"http://127.0.0.1:{os.environ['ORGANON_PORT']}/api/v1/"
items = [{"type": "flashcard@1", "unit_id": v["leaf1"], "body": {"front": f"Pregunta {n}"}, "answer": {"back": "En un lugar de la Mancha"},
          "citations": [{"passage_id": v["p1"], "quote": "En un lugar de la Mancha"}]} for n in range(300)]
ids = []
for chunk in (items[:150], items[150:]):
    req = urllib.request.Request(base + "add_items", json.dumps({"subject_id": v["subject"], "path_id": v["path"], "items": chunk}).encode(), {"content-type": "application/json"})
    ids += json.load(urllib.request.urlopen(req))["item_ids"]
assert len(ids) == 300
print("ok")
PY
cat > "$WORK/deadline.json" <<'JSON'
{"steps": [
  {"op": "put_path", "body": {"subject_id": "${subject}", "document": {
    "schema_version": 1, "id": "spanish-travel", "title": "Spanish", "goal": "travel", "deadline": "2027-02-13",
    "time_target": {"valid_from": "2026-12-01", "minutes": {"mon": 30, "tue": 30, "wed": 30, "thu": 30, "fri": 30, "sat": 30, "sun": 30}},
    "units": ["${leaf1}", "${leaf2}"]}}, "expect": ".path_id == \"${path}\""},
  {"op": "_test/clock", "body": {"now": "2026-12-15T07:00:00-03:00"}},
  {"op": "get_roadmap", "body": {"subject_id": "${subject}", "path_id": "${path}"},
   "expect": "(.deadline.date == \"2027-02-13\") and (.deadline.warning == true) and (.deadline.actual_mean_minutes >= 1.9 and .deadline.actual_mean_minutes <= 2.1) and (.deadline.need_minutes > .deadline.actual_mean_minutes)"}
]}
JSON
run_val.sh VAL_DEV_S11A_5.2 -- "python $WORK/bulk_items.py $EVIDENCE/vars5.json | grep -qx ok"
run_val.sh VAL_DEV_S11A_5.3 -- "python $WORK/seed_time.py $EVIDENCE/vars5.json 2026-12-01T08:00:00 14 2 | grep -qx ok"
run_val.sh VAL_DEV_S11A_5.4 -- "apiseq.py $WORK/deadline.json --vars $EVIDENCE/vars5.json"
```

Pass condition: each command exits 0. The seed files of command 1 are the protocol seeds saved at the start of §7; they run again with a new variables file, so the second subject is separate.

### Step file correction

- `add_items` accepts at most 200 items in one call (`organon/ops/items.py`, `MAX_ITEMS`). The script `bulk_items.py` above sends the 300 items in two calls of 150.
- `import fsrs.optimizer` succeeds without `torch` in fsrs 6.3.4. `optimizer_available()` finds both modules with `importlib.util.find_spec`, so the planner never imports `torch`.
- `retention_set_by_learner` is the `desired_retention` of the path when it is not the default 0.90. The path row has no other mark of a value that the learner set.

```gherkin
Scenario: VAL_DEV_S11A_6 Backlog order, load balance and capacity rules hold on fixtures
  # covers: SYS_STUDY_BacklogOrder, SYS_STUDY_LoadBalance, SYS_STUDY_NewContentFromCapacity, SYS_STUDY_RetentionFromBudget
  Given the clean clone
  When the verifier runs the planner unit tests
  Then no test fails, and the named tests exist
```

```bash
run_val.sh VAL_DEV_S11A_6.1 -- "python -m pytest -q tests/unit/planner"
run_val.sh VAL_DEV_S11A_6.2 -- "python -m pytest -q --collect-only tests/unit/planner | grep -c -E 'test_lowest_predicted_retention_first|test_due_date_goes_to_least_loaded_day_in_fuzz_range|test_new_work_keeps_minutes_in_budget|test_highest_retention_that_fits' | grep -qx 4"
```

Pass condition: each command exits 0. These rules need large fixture states that the API cannot make in a short time, so the VAL runs the named tests. The verifier reads only the exit code and the count.

```gherkin
Scenario: VAL_DEV_S11A_7 The roadmap names the optimizer install when the reviews reach the minimum
  # covers: SYS_STUDY_RetentionFromBudget
  Given the state of VAL_DEV_S11A_4 with 3 reviews and no optimizer extra
  When the server restarts with ORGANON_FSRS_MIN_REVIEWS=3
  Then the roadmap has a parameter note with the reason optimizer_not_installed and the install command
```

```bash
run_val.sh VAL_DEV_S11A_7.1 -- "serve.sh stop && ORGANON_FSRS_MIN_REVIEWS=3 serve.sh start"
run_val.sh VAL_DEV_S11A_7.2 -- "S=\$(jq -r .subject $EVIDENCE/vars.json); P=\$(jq -r .path $EVIDENCE/vars.json); curl -sf -X POST -H 'content-type: application/json' -d \"{\\\"subject_id\\\": \\\"\$S\\\", \\\"path_id\\\": \\\"\$P\\\"}\" http://127.0.0.1:$ORGANON_PORT/api/v1/get_roadmap | jq -e '.param_note.reason == \"optimizer_not_installed\" and .param_note.review_count >= 3 and (.param_note.install_command | contains(\"[optimizer]\"))'"
run_val.sh VAL_DEV_S11A_7.3 -- "serve.sh stop && serve.sh start"
```

Pass condition: each command exits 0. The clock is not kept over a restart; the note does not depend on the clock.

```gherkin
Scenario: VAL_DEV_S11A_8 The unit and integration tests pass
  # covers: SYS_STUDY_TaskEstimates, SYS_STUDY_DeadlineNeed
  When the verifier runs pytest on the new and the old tests
  Then no test fails
```

```bash
run_val.sh VAL_DEV_S11A_8 -- "python -m pytest -q tests testes"
```

Pass condition: exit 0.

After the last VAL: `serve.sh stop`.

## 8. Out of scope

- The Plan section in the web interface and the warning on screen (S11C).
- The fit of the FSRS parameters (S11B). This step only reports the missing optimizer.
- The use of the planner order by the session builder for the next prepared session; the session builder keeps its order.
- Practice task estimates beyond the default (S14E adds the measured practice minutes; until then `practice_task` uses the minutes in the task).
