# S11C: Plan section: roadmap and deadline warning

Wave 11. Model class: low-budget implementer (one view over existing operations). Size: M. Slice: 11.

## 1. Goal

Build the Plan section (`#/plan`) of the web interface: the roadmap of the next 14 days, the time details (target against actual minutes per day), the deadline warning with the daily minutes needed, and the note of a missing optimizer.
Without a deadline the section shows no message that the learner is behind.

- System requirements delivered: `SYS_STUDY_RoadmapView`, `SYS_STUDY_DeadlineAlert`.
- Acceptance scenarios that pass end to end after this step: `VAL_STUDY_ShortfallRestructures`, `VAL_STUDY_DeadlineWarning`.

## 2. Depends on

| Step | What it gives |
|---|---|
| S11A | `get_roadmap` (ledger shape in [README §8.1](../README.md#81-interface-ledger)) |
| S10C | The Progress section and the time details view module `organon/web/static/js/sections/time-details.js` with `renderTimeDetails(container, days)`; the chart style of the design system |
| S10A (through S10C) | `get_time_details` |
| S01B (through S10C) | The app shell, the navigation item `data-nav="plan"`, the hash route `#/plan`, the design tokens |
| S07C (through S10C) | The render pipeline (not needed for this view; Markdown is not shown here) |

## 3. Architecture slice

Components: `CMP_TrackingViews` (Plan) and `CMP_Planner` (read only) ([web-interface.md §2](../../architecture/web-interface.md)).

### 3.1 Module

`organon/web/static/js/sections/plan.js` exports `mount(main: HTMLElement, ctx: ShellContext) -> Promise<void>`, the same interface as the other section modules of S01B. It calls, through the shell API client `ctx.api(op, body)`:

1. `get_roadmap` `{"subject_id": ctx.subjectId, "path_id": ctx.pathId}`.
2. `get_time_details` `{"subject_id", "path_id", "from": <today - 14 days>, "to": <today - 1 day>}` (S10A): the 14 full days before today.

It renders, in this order, inside `<main data-section="plan">`:

| Part | Content | Test ids |
|---|---|---|
| Deadline warning | Only when `deadline.warning` is true: an element with `role="alert"` and the text "To finish by <date>, study <need_minutes rounded up> minutes per day. Your mean of the last 14 days is <actual_mean_minutes> minutes." | `data-testid="deadline-warning"`, with `data-need="<need_minutes>"` |
| Deadline status | When the path has a deadline and no warning: "On track for <date>: <need> minutes per day needed." without `role="alert"` | `data-testid="deadline-status"` |
| Retention | "Retention target <retention × 100>%"; when `extra_minutes_next_retention` is a number: "+<n> min per day for <retention × 100 + 1>%" | `data-testid="retention"` |
| Parameter note | Only when `param_note` is not null: the text "Default memory parameters in use. Install the optimizer to fit them to your <review_count> reviews:" and the command in a `code` element | `data-testid="param-note"` |
| Roadmap | One `section` per day: the date, the planned and available minutes, and one row per task: task kind label, unit title (from `get_outline` titles cached by the shell, else the unit id), minutes | `data-testid="roadmap-day"` with `data-day`, `data-planned`, `data-available`; rows `data-testid="roadmap-task"` |
| Time details | The table of `renderTimeDetails` (S10C): one row per day with target and actual minutes | rows `data-testid="time-day"` with `data-target` and `data-actual` (S10C) |

Rules:

- No other element of the section has `role="alert"`. No text says "behind", "late" or "missed" when `deadline` is null.
- On a screen below 600 CSS pixels, each day is one block in one column; the task rows wrap and do not scroll sideways.
- Each control and link has a box of at least 44 × 44 CSS pixels on touch screens.
- The view reads numbers only from the two responses. It computes no plan value itself.

### 3.2 Must not change

`organon/planner/` (S11A), `organon/time/` (S10A), the shell modules of S01B except one line that registers `plan.js` for `#/plan` if S01B did not do it, `tools/verify/`, `tests/fixtures/corpus/`, the existing installation.

## 4. Frameworks and libraries

Plain ES modules ([decision 0019](../../decisions/0019-web-stack.md)); no new library. Tests: pytest 9.2.0 and playwright 1.65.3.

## 5. Files to create or change

```text
organon/web/static/js/sections/plan.js
organon/web/static/css/plan.css           only if the design system has no class for a day block
tests/e2e/test_plan_section.py
```

## 6. Tests to write first

| Test | Proves |
|---|---|
| `test_plan_section.py::test_shows_14_days_with_tasks` | With a stubbed `get_roadmap` response (Playwright route), 14 `roadmap-day` elements show with their minutes |
| `test_plan_section.py::test_no_alert_without_deadline` | `deadline: null` gives no `role="alert"` and no `deadline-status` |
| `test_plan_section.py::test_warning_shows_needed_minutes` | `deadline.warning: true, need_minutes: 6.2` gives one alert with the text "7 minutes per day" |
| `test_plan_section.py::test_param_note_shows_command` | A `param_note` gives the command text `pip install -e ".[optimizer]"` |
| `test_plan_section.py::test_fits_360_pixels` | At 360 × 740 the page has no sideways scroll |

## 7. VALs

Setup: [protocol §3](../verification-protocol.md#3-setup-from-a-clean-clone) with `STEP=S11C`, then `serve.sh start`.
Save SEED_SUBJECT, SEED_CORPUS, SEED_PATH and SEED_ITEMS of [protocol §7.3](../verification-protocol.md#73-seeds) and run them in order with `--vars $EVIDENCE/vars.json`.
Save the script `seed_time.py` of [S11A §7](S11A-planner.md#7-vals) to `$WORK/seed_time.py` (same text; it sends a heartbeat each 30 s).

```gherkin
Scenario: VAL_DEV_S11C_1 The roadmap fits the actual time and shows no "behind" message
  # covers: SYS_STUDY_RoadmapView
  Given a path with a target of 30 minutes per day and no deadline
  And the learner studied 15 minutes per day for 14 days
  When the learner opens the Plan section on the computer and on the phone
  Then 14 days show, each with at most 15 planned minutes
  And no alert and no deadline status show
  And the page fits the screen, has touch targets of 44 pixels, and passes the accessibility check
```

```bash
run_val.sh VAL_DEV_S11C_1.1 -- "python $WORK/seed_time.py $EVIDENCE/vars.json 2026-12-01T08:00:00 14 15 | grep -qx ok"
run_val.sh VAL_DEV_S11C_1.2 -- "curl -sf -X POST -H 'content-type: application/json' -d '{\"now\": \"2026-12-15T07:00:00-03:00\"}' http://127.0.0.1:$ORGANON_PORT/api/v1/_test/clock > /dev/null"
run_val.sh VAL_DEV_S11C_1.3 -- "browse.py --val VAL_DEV_S11C_1 --do goto:/#/plan --do expect-visible:[data-section=plan] --do expect-count:[data-testid=roadmap-day]=14 --do 'eval:[...document.querySelectorAll(\"[data-testid=roadmap-day]\")].every(e => Number(e.dataset.planned) <= 15)=true' --do 'expect-count:[role=alert]=0' --do expect-count:[data-testid=deadline-status]=0 --do 'eval:/behind|late|missed/i.test(document.querySelector(\"main\").innerText)=false' --do check:fits-width --do check:touch-targets --do check:axe --do check:no-external --do check:console-clean --do shot:plan-no-deadline"
```

Pass condition: each command exits 0, and `$EVIDENCE/VAL_DEV_S11C_1/` has the four screenshots `plan-no-deadline-<profile>.png`.

```gherkin
Scenario: VAL_DEV_S11C_2 The time details show the target and the actual time
  # covers: SYS_STUDY_RoadmapView
  Given the state of VAL_DEV_S11C_1
  When the learner opens the time details in the Plan section
  Then each of the last 14 days shows the target 30 and the actual 15
```

```bash
run_val.sh VAL_DEV_S11C_2 -- "browse.py --val VAL_DEV_S11C_2 --do goto:/#/plan --do expect-count:[data-testid=time-day]=14 --do 'eval:[...document.querySelectorAll(\"[data-testid=time-day]\")].filter(e => e.dataset.target === \"30\" && Number(e.dataset.actual) === 15).length=14' --do check:fits-width --do shot:time-details"
```

Pass condition: exit 0. The rows are the 14 days before today, 2026-12-01 to 2026-12-14.

```gherkin
Scenario: VAL_DEV_S11C_3 A deadline with too little time shows the warning with the daily minutes needed
  # covers: SYS_STUDY_DeadlineAlert
  Given a second subject with 300 new items and a deadline on 2027-02-13
  And the learner studied 2 minutes per day for 14 days
  When the learner opens the Plan section of that path
  Then one alert shows with the needed minutes per day, which are more than 2
```

```bash
run_val.sh VAL_DEV_S11C_3.1 -- "for s in seed_subject seed_corpus seed_path seed_items; do apiseq.py $WORK/\$s.json --vars $EVIDENCE/vars3.json || exit 1; done"
cat > "$WORK/bulk_items.py" <<'PY'
import json, os, sys, urllib.request
v = json.load(open(sys.argv[1]))
base = f"http://127.0.0.1:{os.environ['ORGANON_PORT']}/api/v1/"
items = [{"type": "flashcard@1", "unit_id": v["leaf1"], "body": {"front": f"Pregunta {n}"}, "answer": {"back": "En un lugar de la Mancha"},
          "citations": [{"passage_id": v["p1"], "quote": "En un lugar de la Mancha"}]} for n in range(300)]
def add(batch):
    req = urllib.request.Request(base + "add_items", json.dumps({"subject_id": v["subject"], "path_id": v["path"], "items": batch}).encode(), {"content-type": "application/json"})
    return json.load(urllib.request.urlopen(req))["item_ids"]
assert sum(len(add(items[start:start + 150])) for start in range(0, 300, 150)) == 300
print("ok")
PY
cat > "$WORK/deadline.json" <<'JSON'
{"steps": [
  {"op": "put_path", "body": {"subject_id": "${subject}", "document": {
    "schema_version": 1, "id": "spanish-travel", "title": "Spanish", "goal": "travel", "deadline": "2027-02-13",
    "time_target": {"valid_from": "2026-12-01", "minutes": {"mon": 30, "tue": 30, "wed": 30, "thu": 30, "fri": 30, "sat": 30, "sun": 30}},
    "units": ["${leaf1}", "${leaf2}"]}}},
  {"op": "set_active_path", "body": {"subject_id": "${subject}", "path_id": "${path}"}},
  {"op": "_test/clock", "body": {"now": "2026-12-15T07:00:00-03:00"}}
]}
JSON
run_val.sh VAL_DEV_S11C_3.2 -- "python $WORK/bulk_items.py $EVIDENCE/vars3.json | grep -qx ok && python $WORK/seed_time.py $EVIDENCE/vars3.json 2026-12-01T08:00:00 14 2 | grep -qx ok"
run_val.sh VAL_DEV_S11C_3.3 -- "apiseq.py $WORK/deadline.json --vars $EVIDENCE/vars3.json"
run_val.sh VAL_DEV_S11C_3.4 -- "browse.py --val VAL_DEV_S11C_3 --do goto:/#/plan --do expect-count:[role=alert]=1 --do expect-visible:[data-testid=deadline-warning] --do 'expect-text:[data-testid=deadline-warning]=minutes per day' --do 'eval:Number(document.querySelector(\"[data-testid=deadline-warning]\").dataset.need) > 2=true' --do check:fits-width --do check:touch-targets --do check:axe --do check:console-clean --do shot:plan-deadline"
```

Pass condition: each command exits 0. `set_active_path` makes the second subject the active one, so the shell opens its path.

```gherkin
Scenario: VAL_DEV_S11C_4 The plan names the optimizer install when the reviews reach the minimum
  # covers: SYS_STUDY_RoadmapView
  Given the second subject with at least 3 reviews and no optimizer extra
  When the server runs with ORGANON_FSRS_MIN_REVIEWS=3 and the learner opens the Plan section
  Then the parameter note shows the install command
```

```bash
cat > "$WORK/three_reviews.py" <<'PY'
import json, os, sys, urllib.request
BASE = f"http://127.0.0.1:{os.environ['ORGANON_PORT']}/api/v1/"
CONTENT = {"flashcard@1": {"rating": 3}, "choice@1": {"selected": [1]}, "typed-answer@1": {"text": "Mancha"}}
def call(op, body):
    req = urllib.request.Request(BASE + op, json.dumps(body).encode(), {"content-type": "application/json"})
    return json.load(urllib.request.urlopen(req))
v = json.load(open(sys.argv[1]))
call("_test/clock", {"now": "2026-12-15T08:00:00-03:00"})
call("_test/prebuild", {"subject_id": v["subject"], "path_id": v["path"]})
t = call("get_today", {"subject_id": v["subject"], "device": "computer"})
item = t["items"][0]
for _ in range(3):
    out = call("submit_input", {"subject_id": v["subject"], "session_id": t["session_id"], "item_id": item["item_id"], "context": "review",
                                "content": CONTENT[item["type"]], "started_at": "2026-12-15T08:00:00-03:00", "seconds": 10})
    item = out["next_item"]
print("ok")
PY
run_val.sh VAL_DEV_S11C_4.1 -- "python $WORK/three_reviews.py $EVIDENCE/vars3.json | grep -qx ok"
run_val.sh VAL_DEV_S11C_4.2 -- "serve.sh stop && ORGANON_FSRS_MIN_REVIEWS=3 serve.sh start"
run_val.sh VAL_DEV_S11C_4.3 -- "browse.py --val VAL_DEV_S11C_4 --do goto:/#/plan --do expect-visible:[data-testid=param-note] --do 'expect-text:[data-testid=param-note]=.[optimizer]' --do check:fits-width --do shot:param-note"
run_val.sh VAL_DEV_S11C_4.4 -- "serve.sh stop && serve.sh start"
```

Pass condition: each command exits 0. The `context` `review` is accepted for each item of a prepared session; S07B stores it as given.

```gherkin
Scenario: VAL_DEV_S11C_5 The section works with the network off after it loads
  # covers: SYS_STUDY_RoadmapView
  Given the Plan section is open on a phone
  When the network goes off and the learner moves to Today and back to Plan
  Then the shell shows its offline state and no console error, and with the network on again the roadmap shows
  limit: chromium-only
```

```bash
run_val.sh VAL_DEV_S11C_5 -- "browse.py --val VAL_DEV_S11C_5 --profiles phone360,pixel7 --do goto:/#/plan --do expect-count:[data-testid=roadmap-day]=14 --do offline:on --do tap:[data-nav=today] --do expect-visible:[data-testid=offline-banner] --do offline:off --do tap:[data-testid=nav-more] --do tap:[data-nav=plan] --do expect-count:[data-testid=roadmap-day]=14 --do shot:plan-after-offline"
```

Pass condition: exit 0. `data-testid="offline-banner"` is the offline state of the S01B shell. On a phone, Plan is in the "More" sheet of the S01B shell, so the VAL opens that sheet first.

```gherkin
Scenario: VAL_DEV_S11C_6 The browser tests of the step pass
  # covers: SYS_STUDY_RoadmapView, SYS_STUDY_DeadlineAlert
  When the verifier runs the end-to-end tests of the Plan section and all other tests
  Then no test fails
```

```bash
run_val.sh VAL_DEV_S11C_6 -- "python -m pytest -q tests testes"
```

Pass condition: exit 0.

After the last VAL: `serve.sh stop`.

## 8. Out of scope

- Any plan computation (S11A) and the parameter fit (S11B).
- An editor for the time target and the deadline: the Path setup section has it (S06C).
- Start of a task from the roadmap; the Today section starts the session.
