# S10B: Score per week, predicted retention and calibration

Wave 9. Model class: low-budget implementer (SQL queries with fixture rows). Size: M. Slice: 10.

## 1. Goal

Compute the progress values of a path from the stored records only: the score of test answers per week for each part of the path, the predicted retention today and at the deadline, and the calibration of the confidence.
This step is the server part. S10C shows the values.

- System requirements delivered: `SYS_STUDY_ProgressSeries`, `SYS_STUDY_ProgressFromRecords`, `SYS_STUDY_PredictedRetention`, `SYS_STUDY_Calibration`.
- Acceptance scenarios moved forward: `VAL_STUDY_ProgressOverTime`.

## 2. Depends on

| Step | What it gives |
|---|---|
| S09A | Inputs with `context` and `confidence`; the flag filter; pretest rule |
| S07A | `item_schedule.fsrs_json` (the `Card.to_dict()` of fsrs 6.3.4), `scheduler.retrievability(card, at)` |
| S06A (through S09A) | Path units, path deadline, `update_path_settings` |

## 3. Architecture slice

Components: `CMP_Progress`, `CMP_Scheduler` (retrievability).
Read first: [plan-and-time.md §5 and §6](../../architecture/plan-and-time.md), [learning-engine.md §6](../../architecture/learning-engine.md), the [README ledger](../README.md#81-interface-ledger) (`get_progress`).

### 3.1 Modules and their public interfaces

| Module | Public interface |
|---|---|
| `organon/progress/parts.py` | `path_parts(conn, path_id) -> list[Part]`: one part `path` (the path), one part `parent` per distinct parent unit of the path units, one part `unit` per path unit. `Part(part_id, kind, title, unit_ids)` |
| `organon/progress/scores.py` | `weekly_scores(rows: list[AnswerRow], tz) -> list[WeekScore]`. Pure. A week is the ISO week of the local date of `input.started_at`, labelled `YYYY-Www`. `score` = correct ÷ answered, rounded to 3 decimals. Only weeks with at least one answer are listed, oldest first |
| `organon/progress/calibration.py` | `calibration(rows: list[AnswerRow]) -> Calibration`. Pure. Counts of answered and correct for `sure` and for `not_sure` |
| `organon/progress/retention.py` | `mean_retention(cards: list[CardState], at: datetime) -> float or None`: mean of `retrievability(card, at)` over items with at least one review, rounded to 3 decimals; `None` when no item has a review |
| `organon/progress/queries.py` | `answer_rows(conn, path_id) -> list[AnswerRow]` with the query of §3.3 |
| `organon/ops/progress.py` | `get_progress` |

### 3.2 Operation

| Operation | Who | Writes | Input | Output |
|---|---|---|---|---|
| `get_progress` | W, A | no | `{"subject_id", "path_id"}` | Ledger shape: `{"parts": [{"part_id", "kind", "title", "weeks": [{"week", "answered", "correct", "score"}], "retention_today", "retention_deadline", "calibration": {"sure": {"answered", "correct"}, "not_sure": {"answered", "correct"}}}]}`. Parts in the order: path, then each parent in path order, then each unit in path order. `retention_deadline` is null when the path has no deadline |

### 3.3 Rules and the query

| Rule | Detail |
|---|---|
| Answer | An input with `context = 'test'` and a grade with `grader <> 'agent'` |
| Correct | `grade.rating >= 3` |
| Left out | Inputs of `pretest`, `review` and `practice` contexts; items with an open flag; retired items |
| Retention today | `clock.now()` |
| Retention at the deadline | The deadline date at 00:00 local, with the current item states (no more reviews) |
| Source | Every value is a query over `input`, `grade`, `item`, `item_flag`, `item_schedule` and `path_unit`. No value is stored or typed by hand |

```sql
SELECT i.id, i.item_id, i.unit_id, i.started_at, i.confidence, g.rating
FROM input i
JOIN grade g ON g.input_id = i.id AND g.grader <> 'agent'
JOIN item it ON it.id = i.item_id
WHERE it.path_id = :path AND i.context = 'test' AND it.status = 'active'
  AND NOT EXISTS (SELECT 1 FROM item_flag f WHERE f.item_id = it.id AND f.handled_at IS NULL)
ORDER BY i.started_at, i.id
```

### 3.4 Must not change

`pscpp/desempenho.py` and the existing panel, `tools/verify/`, `tests/fixtures/corpus/`, the ledger shapes.

## 4. Frameworks and libraries

fsrs 6.3.4 (through S07A). No new library.

## 5. Files to create or change

```text
organon/progress/__init__.py  organon/progress/parts.py  organon/progress/scores.py
organon/progress/calibration.py  organon/progress/retention.py  organon/progress/queries.py
organon/ops/progress.py
tests/unit/progress/test_scores.py  tests/unit/progress/test_calibration.py
tests/unit/progress/test_retention.py  tests/integration/test_progress_api.py
```

## 6. Tests to write first

| Test | Proves |
|---|---|
| `test_scores.py::test_iso_weeks_and_rounding` | Fixture rows on 2026-12-07, 2026-12-14 and 2026-12-21 give `2026-W50`, `2026-W51`, `2026-W52` with scores 0.5, 1.0, 0.667 |
| `test_scores.py::test_local_date_decides_week` | An answer at 2026-12-13T23:30-03:00 is in `2026-W50` |
| `test_calibration.py::test_counts_by_confidence` | 5 sure (4 correct) and 2 not sure (1 correct) give those counts |
| `test_retention.py::test_mean_over_reviewed_items_only` | A new item without a review is left out; none reviewed gives `None` |
| `test_retention.py::test_deadline_value_not_above_today` | For the same cards, the value at a later date is less than or equal to the value today |
| `test_progress_api.py::test_pretest_and_flagged_are_left_out` | A wrong pretest answer and a flagged item do not change any value |
| `test_progress_api.py::test_parts_order_and_kinds` | The first part is `path`; parents come before units |

## 7. VALs

Setup: [protocol §3](../verification-protocol.md#3-setup-from-a-clean-clone) with `STEP=S10B`, `serve.sh start`, then SEED_SUBJECT, SEED_CORPUS, SEED_PATH, SEED_ITEMS, SEED_SESSION, SEED_TODAY and the helper `$WORK/post.sh` of [S09A](S09A-inputs-and-flags.md#7-vals).

Seed `SEED_TESTS_3W` (minimum S10B; after SEED_TODAY). It answers test items on three Mondays. Save as `$WORK/seed_tests.py` and run `python $WORK/seed_tests.py`:

```python
import json, os, httpx
v = json.load(open(os.environ["EVIDENCE"] + "/vars.json"))
base = f"http://127.0.0.1:{os.environ['ORGANON_PORT']}/api/v1/"
S, A = v["subject"], v["path"]
item5 = None
ok3, bad3 = {"selected": [1]}, {"selected": [0]}
ok4, bad4 = {"text": "Mancha"}, {"text": "Castilla"}
weeks = {
    "2026-12-07": [("item3", ok3, "sure", "test"), ("item4", bad4, "sure", "test")],
    "2026-12-14": [("item3", ok3, "sure", "test"), ("item4", ok4, "not_sure", "test")],
    "2026-12-21": [("item3", bad3, "not_sure", "test"), ("item4", ok4, "sure", "test"), ("item5", {"rating": 3}, "sure", "test"), ("item4", bad4, None, "pretest")],
}
with httpx.Client(timeout=60) as c:
    def post(op, body):
        r = c.post(base + op, json=body); r.raise_for_status(); return r.json()
    for day, answers in weeks.items():
        post("_test/clock", {"now": f"{day}T09:00:00-03:00"})
        post("_test/prebuild", {"subject_id": S, "path_id": A})
        t = post("get_today", {"subject_id": S, "device": "computer"})
        for n, (key, content, conf, ctx) in enumerate(answers):
            item = v.get(key) or [x["item_id"] for x in t["items"] + t["pretest"] if x["unit_id"] == v["leaf2"]][0]
            body = {"subject_id": S, "session_id": t["session_id"], "item_id": item, "context": ctx, "content": content,
                    "started_at": f"{day}T09:0{n}:00-03:00", "seconds": 8}
            if conf:
                body["confidence"] = conf
            post("submit_input", body)
print("ok")
```

`item5` is the flashcard of the second leaf unit; the script finds it in today. The expected values follow from the table:

| Part | 2026-W50 | 2026-W51 | 2026-W52 |
|---|---|---|---|
| Path | 1 of 2, 0.5 | 2 of 2, 1.0 | 2 of 3, 0.667 |
| First leaf unit | 1 of 2, 0.5 | 2 of 2, 1.0 | 1 of 2, 0.5 |
| Second leaf unit | none | none | 1 of 1, 1.0 |

Calibration of the path: sure 5 answered, 4 correct; not sure 2 answered, 1 correct.

```gherkin
Scenario: VAL_DEV_S10B_1 Test answers on three weeks give the score per week for each part
  # covers: SYS_STUDY_ProgressSeries
  Given the test answers of SEED_TESTS_3W
  When the learner asks for the progress of the path
  Then the path part has the weeks 2026-W50, 2026-W51, 2026-W52 with the scores 0.5, 1.0 and 0.667
  And the first unit has 0.5, 1.0, 0.5 and the second unit has only 2026-W52 with 1.0
  And the wrong pretest answer is not counted
```

```bash
run_val.sh VAL_DEV_S10B_1.1 -- "python $WORK/seed_tests.py"
run_val.sh VAL_DEV_S10B_1.2 -- "S=\$(jq -r .subject $EVIDENCE/vars.json); A=\$(jq -r .path $EVIDENCE/vars.json); $WORK/post.sh _test/clock '{\"now\": \"2026-12-22T09:00:00-03:00\"}' > /dev/null && $WORK/post.sh get_progress \"{\\\"subject_id\\\": \\\"\$S\\\", \\\"path_id\\\": \\\"\$A\\\"}\" > $EVIDENCE/progress.json && jq -e '.parts[0].kind == \"path\" and ([.parts[0].weeks[] | [.week, .answered, .correct, .score]] == [[\"2026-W50\",2,1,0.5],[\"2026-W51\",2,2,1],[\"2026-W52\",3,2,0.667]])' $EVIDENCE/progress.json"
run_val.sh VAL_DEV_S10B_1.3 -- "U1=\$(jq -r .leaf1 $EVIDENCE/vars.json); U2=\$(jq -r .leaf2 $EVIDENCE/vars.json); jq -e --arg a \"\$U1\" --arg b \"\$U2\" '([.parts[] | select(.kind == \"unit\" and .part_id == \$a) | .weeks[] | .score] == [0.5, 1, 0.5]) and ([.parts[] | select(.kind == \"unit\" and .part_id == \$b) | .weeks[] | [.week, .score]] == [[\"2026-W52\", 1]])' $EVIDENCE/progress.json"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S10B_2 The calibration shows the confidence against the share of correct answers
  # covers: SYS_STUDY_Calibration
  Given the test answers of SEED_TESTS_3W
  Then the path part has sure 5 answered and 4 correct, and not sure 2 answered and 1 correct
```

```bash
run_val.sh VAL_DEV_S10B_2 -- "jq -e '.parts[0].calibration == {\"sure\": {\"answered\": 5, \"correct\": 4}, \"not_sure\": {\"answered\": 2, \"correct\": 1}}' $EVIDENCE/progress.json"
```

Pass condition: exit 0.

```gherkin
Scenario: VAL_DEV_S10B_3 The predicted retention comes from the FSRS states, today and at the deadline
  # covers: SYS_STUDY_PredictedRetention
  Given the reviewed items of the path
  When the verifier computes the mean retrievability with the fsrs library from item_schedule
  Then it equals retention_today of the path part
  When the learner sets a deadline of 2027-03-01
  Then retention_deadline equals the mean retrievability on 2027-03-01 and is not above retention_today
```

```bash
run_val.sh VAL_DEV_S10B_3.1 -- "S=\$(jq -r .subject $EVIDENCE/vars.json); A=\$(jq -r .path $EVIDENCE/vars.json); $WORK/post.sh update_path_settings \"{\\\"subject_id\\\": \\\"\$S\\\", \\\"path_id\\\": \\\"\$A\\\", \\\"deadline\\\": \\\"2027-03-01\\\"}\" > /dev/null && $WORK/post.sh get_progress \"{\\\"subject_id\\\": \\\"\$S\\\", \\\"path_id\\\": \\\"\$A\\\"}\" > $EVIDENCE/progress2.json"
run_val.sh VAL_DEV_S10B_3.2 -- "S=\$(jq -r .subject $EVIDENCE/vars.json); A=\$(jq -r .path $EVIDENCE/vars.json); python - $ORGANON_HOME/subjects/\$S/subject.sqlite \$A $EVIDENCE/progress2.json <<'PY'
import datetime, json, sqlite3, sys
from fsrs import Card, Scheduler
c = sqlite3.connect(sys.argv[1])
row = c.execute('SELECT params_json FROM fsrs_params ORDER BY fitted_at DESC LIMIT 1').fetchone() if c.execute(\"SELECT 1 FROM sqlite_master WHERE name='fsrs_params'\").fetchone() else None
sch = Scheduler(parameters=json.loads(row[0])) if row else Scheduler()
cards = [Card.from_dict(json.loads(j)) for (j,) in c.execute(\"SELECT s.fsrs_json FROM item_schedule s JOIN item i ON i.id = s.item_id WHERE i.path_id = ? AND i.status = 'active' AND s.reps > 0\", (sys.argv[2],))]
tz = datetime.timezone(datetime.timedelta(hours=-3))
def mean(at):
    return round(sum(sch.get_card_retrievability(k, at) for k in cards) / len(cards), 3)
p = json.load(open(sys.argv[3]))['parts'][0]
today = mean(datetime.datetime(2026, 12, 22, 9, 0, tzinfo=tz))
dl = mean(datetime.datetime(2027, 3, 1, 0, 0, tzinfo=tz))
assert abs(p['retention_today'] - today) <= 0.001, (p['retention_today'], today)
assert abs(p['retention_deadline'] - dl) <= 0.001, (p['retention_deadline'], dl)
assert p['retention_deadline'] <= p['retention_today']
print('ok')
PY"
```

Pass condition: both commands exit 0 and the last line of `VAL_DEV_S10B_3.2/out.txt` is `ok`. The server clock is 2026-12-22T09:00-03:00 from VAL 1.

```gherkin
Scenario: VAL_DEV_S10B_4 Each score equals a query over the stored inputs
  # covers: SYS_STUDY_ProgressFromRecords
  Given the stored inputs and grades
  When the verifier runs the query of the step and counts per ISO week
  Then each week of the path part equals the counts of the query
```

```bash
run_val.sh VAL_DEV_S10B_4 -- "S=\$(jq -r .subject $EVIDENCE/vars.json); A=\$(jq -r .path $EVIDENCE/vars.json); python - $ORGANON_HOME/subjects/\$S/subject.sqlite \$A $EVIDENCE/progress2.json <<'PY'
import collections, datetime, json, sqlite3, sys
c = sqlite3.connect(sys.argv[1])
q = '''SELECT i.started_at, g.rating FROM input i JOIN grade g ON g.input_id = i.id AND g.grader <> 'agent'
JOIN item it ON it.id = i.item_id WHERE it.path_id = ? AND i.context = 'test' AND it.status = 'active'
AND NOT EXISTS (SELECT 1 FROM item_flag f WHERE f.item_id = it.id AND f.handled_at IS NULL)'''
tz = datetime.timezone(datetime.timedelta(hours=-3))
n, k = collections.Counter(), collections.Counter()
for at, rating in c.execute(q, (sys.argv[2],)):
    y, w, _ = datetime.datetime.fromisoformat(at).astimezone(tz).isocalendar()
    key = f'{y}-W{w:02d}'
    n[key] += 1; k[key] += rating >= 3
weeks = json.load(open(sys.argv[3]))['parts'][0]['weeks']
assert {x['week']: (x['answered'], x['correct'], x['score']) for x in weeks} == {w: (n[w], k[w], round(k[w] / n[w], 3)) for w in n}
print('ok')
PY"
```

Pass condition: exit 0 and the last line of `out.txt` is `ok`.

```gherkin
Scenario: VAL_DEV_S10B_5 The unit and integration tests pass
  # covers: SYS_STUDY_ProgressSeries, SYS_STUDY_ProgressFromRecords, SYS_STUDY_PredictedRetention, SYS_STUDY_Calibration
  Given the clean clone
  When the verifier runs pytest
  Then no test fails
```

```bash
run_val.sh VAL_DEV_S10B_5 -- "python -m pytest -q tests testes"
```

Pass condition: exit 0.

After the last VAL: `serve.sh stop`.

## 8. Out of scope

- The Progress view and charts (S10C).
- Metric series of practice tasks (S14E).
- The recency-weighted mastery of `scripts/dominio.py`, which the platform does not keep as a default.
