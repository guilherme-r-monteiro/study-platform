# S09A: Written input, confidence, pretest, history, weak points and flags

Wave 8. Model class: low-budget implementer (queries and rows on the input record). Size: M. Slice: 9.

## 1. Goal

Extend the input record so that the learner can write a summary or a free debate of a unit, give a confidence rating on test items, try a pretest before a new unit, see the history of an item or a unit, see the weak points, and flag a wrong item.
This step is the server part. S09C adds the views.

- System requirements delivered: `SYS_STUDY_WrittenInput`, `SYS_STUDY_ConfidenceRating`, `SYS_STUDY_Pretest`, `SYS_STUDY_InputHistory`, `SYS_STUDY_WeakPoints`, `SYS_STUDY_ItemFlag`.
- Acceptance scenarios moved forward: `VAL_STUDY_InputsStoredAndCompared`, `VAL_STUDY_FreeDebate`.

## 2. Depends on

| Step | What it gives |
|---|---|
| S07B | `input`, `grade`, `item_schedule`, `prepared_session`, `session` tables; `get_today`, `submit_input`; the session builder; `_test/prebuild` |
| S06B (through S07B) | `item`, `get_item_source`; items with units |
| S01A (through S07B) | Operation registry, error shape, clock, `_test/clock` |

## 3. Architecture slice

Components: `CMP_InputRecorder`, `CMP_SessionBuilder` (pretest and flag filter), `CMP_ItemBank` (flags), `CMP_Records` (flags for the agent), `CMP_Progress` (weak points).
Read first: [learning-engine.md §2, §5 and §6](../../architecture/learning-engine.md), [agent-api.md §2.4 and §2.6](../../architecture/agent-api.md), [data-model.md §2.2 and §2.3](../../architecture/data-model.md), the [README ledger](../README.md#81-interface-ledger).

### 3.1 Modules and their public interfaces

| Module | Public interface |
|---|---|
| `organon/engine/recorder.py` | Changed. `record_written(conn, unit_id, kind: WrittenKind, text, started_at, seconds, session_id) -> str`. `WrittenKind` = `StrEnum("summary", "debate")`. The rule "`context == test` needs a confidence" is in `validate_confidence(context, confidence)`, which raises `Invalid(code="confidence_required", field="confidence")` |
| `organon/engine/pretest.py` | `pretest_entries(conn, path_id, new_unit_ids) -> list[SessionItem]`: each active, not flagged item of each new unit, with `context = "pretest"`. A unit is new when it has no input with a context other than `pretest` |
| `organon/engine/session_builder.py` | Changed: (1) items with an open flag are left out; (2) each prepared session stores the pretest entries of its new units in `items_json` under the key `pretest`. `get_today` and `get_session` return them as `pretest` |
| `organon/engine/scheduler_service.py` (or the place of S07B that calls `scheduler.review`) | Changed: an input with `context = "pretest"` never calls `review` and never changes `item_schedule` |
| `organon/items/flags.py` | `flag(conn, item_id, reason) -> str`; `open_flags(conn, path_id) -> list[Flag]`; `handle(conn, flag_id, action: FlagAction, note) -> Flag`. `FlagAction` = `StrEnum("fixed", "retired", "kept")`. `retired` sets `item.status = 'retired'`. After `flag` and `handle`, a `prebuild` job of the path starts |
| `organon/progress/weak_points.py` | `weak_points(conn, path_id, unit_id, limit) -> list[WeakPoint]` with the query of §3.4 |
| `organon/records/history.py` | `input_history(conn, item_id or unit_id) -> list[HistoryEntry]` in time order (`started_at`, then `input.id`) |
| `organon/ops/inputs.py` | `submit_written`, `get_input_history`, `get_weak_points` |
| `organon/ops/flags.py` | `flag_item`, `list_flags`, `handle_flag` |

### 3.2 Operations

| Operation | Who | Writes | Input | Output |
|---|---|---|---|---|
| `submit_written` | W | yes | `{"subject_id", "unit_id", "kind": "summary" or "debate", "text": str (1 to 50,000), "started_at", "seconds": number ≥ 0, "session_id"?}` | `{"input_id", "at"}` |
| `submit_input` | W | yes | Changed only in its rules: `context = "test"` without `confidence` gives 422 `confidence_required`; `context = "pretest"` stores the input and the grade but no schedule change; the output `next_item` never is a pretest entry | Same shape as the ledger |
| `get_today`, `get_session` | W | no | Same input | Same output plus `"pretest": [session_item]` (context `pretest`); `items` never holds an item with an open flag |
| `get_input_history` | A, W | no | Ledger shape | Ledger shape; `kind` is `answer`, `summary`, `debate` or another kind of S07B; `source_link` = `{"item_id", "unit_id", "source_id"}` |
| `get_weak_points` | A, W | no | Ledger shape; `limit` default 5, maximum 100 | Ledger shape, ranked by §3.4 |
| `flag_item` | W | yes | Ledger shape; `reason` 1 to 2,000 characters | `{"flag_id"}` |
| `list_flags` | A | no | Ledger shape | Ledger shape, oldest first |
| `handle_flag` | A | yes | Ledger shape | `{"flag_id", "handled_at", "action"}`; a handled flag gives 409 `flag_already_handled` |

Input contents that the VALs send, from the input schemas of S02E: `flashcard@1` `{"rating": 1 to 4}`, `choice@1` `{"selected": [index]}`, `typed-answer@1` `{"text": str}`.

### 3.3 Tables (migration `0900_inputs_and_flags.sql`)

| Table | Change |
|---|---|
| `item_flag` | New, columns of [data-model.md §2.2](../../architecture/data-model.md); `action CHECK (action IN ('fixed','retired','kept'))` |
| `input` | No column change. Written inputs use `kind` `summary` or `debate`, `item_id` NULL, `unit_id` set, `context = 'practice'`, `content_json = {"text": ...}`. The `kind` check of S07B must list `summary` and `debate`; if it does not, this migration rebuilds `input` with the SQLite 12-step table change and keeps every row |
| `grade` | No change. A written input has no grade row |

### 3.4 Rules

| Rule | Detail |
|---|---|
| Wrong answer | A `grade` row with `rating = 1` and `grader IN ('rule','plugin','self')` |
| Weak points | `SELECT i.item_id, SUM(g.rating = 1) AS wrong, COUNT(*) AS answered FROM input i JOIN grade g ON g.input_id = i.id JOIN item it ON it.id = i.item_id WHERE it.path_id = :path AND (:unit IS NULL OR i.unit_id = :unit) AND i.context IN ('review','test') AND g.grader <> 'agent' AND it.status = 'active' AND NOT EXISTS (SELECT 1 FROM item_flag f WHERE f.item_id = it.id AND f.handled_at IS NULL) GROUP BY i.item_id HAVING wrong > 0 ORDER BY wrong DESC, answered DESC, i.item_id LIMIT :limit` |
| Flag effect | An item with an open flag is not in a session, not in the weak points and not in the progress values (S10B uses the same `NOT EXISTS` filter) |
| Pretest | Pretest inputs are stored with their grade and shown in the history. They never change a schedule and never count in weak points or progress |

### 3.5 Must not change

`pscpp/`, `tools/verify/`, `tests/fixtures/corpus/`, the scheduler module of S07A, the shapes of the ledger except the added `pretest` key of `get_today` and `get_session`.

## 4. Frameworks and libraries

No new library. fastapi 0.165.1, pydantic 2.14.4, pytest 9.2.0.

## 5. Files to create or change

```text
organon/engine/recorder.py  organon/engine/pretest.py  organon/engine/session_builder.py
organon/items/flags.py  organon/progress/weak_points.py  organon/records/history.py
organon/ops/inputs.py  organon/ops/flags.py
organon/store/migrations/0900_inputs_and_flags.sql
tests/unit/engine/test_pretest.py  tests/unit/engine/test_confidence.py
tests/unit/progress/test_weak_points.py  tests/unit/items/test_flags.py
tests/integration/test_written_and_history.py  tests/integration/test_flags_api.py
```

## 6. Tests to write first

| Test | Proves |
|---|---|
| `test_pretest.py::test_new_unit_items_are_pretest_entries` | A unit with no input gives one pretest entry per active item |
| `test_pretest.py::test_unit_with_review_input_is_not_new` | After one `review` input, the unit gives no pretest entries |
| `test_pretest.py::test_pretest_input_keeps_schedule` | A wrong pretest answer leaves `item_schedule` unchanged |
| `test_confidence.py::test_test_context_needs_confidence` | `context = test` without `confidence` raises `confidence_required` |
| `test_weak_points.py::test_rank_by_wrong_then_answered` | Fixture rows give the order `[c, a, b]` for wrong counts 3, 2, 2 with answered 3, 5, 2 |
| `test_weak_points.py::test_pretest_agent_and_flagged_are_out` | Wrong pretest answers, agent grades and flagged items do not count |
| `test_flags.py::test_flagged_item_leaves_prepared_session` | After `flag`, a new prebuild has no entry of the item |
| `test_flags.py::test_retired_action_retires_item` | `handle(..., retired)` sets `item.status = retired` |
| `test_written_and_history.py::test_summary_and_debate_are_stored_with_unit` | Both inputs are in the history of the unit with their kind and text |
| `test_written_and_history.py::test_history_is_in_time_order` | Inputs at three fixed clock times come back in time order |
| `test_flags_api.py::test_open_flags_until_handled` | `list_flags` open has the flag before `handle_flag` and not after |

## 7. VALs

Setup: [protocol §3](../verification-protocol.md#3-setup-from-a-clean-clone) with `STEP=S09A`, `serve.sh start`, then SEED_SUBJECT, SEED_CORPUS, SEED_PATH, SEED_ITEMS, SEED_SESSION. Each seed is saved to `$WORK/<SEED>.json` and run with `apiseq.py $WORK/<SEED>.json --vars $EVIDENCE/vars.json`.

Seed `SEED_TODAY` (minimum S09A; after SEED_SESSION) opens today and saves the session id as `session`. The setup block saves the seeds, starts the server and runs them in order into `$EVIDENCE/vars.json`:

```bash
serve.sh start
cat > "$WORK/SEED_SESSION.json" <<'JSON'
{"steps": [
  {"op": "_test/clock", "body": {"now": "2026-12-07T08:00:00-03:00"}},
  {"op": "_test/prebuild", "body": {"subject_id": "${subject}", "path_id": "${path}"}, "expect": ".prepared_ids | length == 2"}
]}
JSON
cat > "$WORK/SEED_TODAY.json" <<'JSON'
{"steps": [
  {"op": "get_today", "body": {"subject_id": "${subject}", "device": "computer"}, "save": {"session": ".session_id"}}
]}
JSON
for s in SEED_SUBJECT SEED_CORPUS SEED_PATH SEED_ITEMS SEED_SESSION; do apiseq.py "$WORK/$s.json" --vars "$EVIDENCE/vars.json"; done
```

A helper for the VALs (save as `$WORK/post.sh`, `chmod +x`): `post.sh <op> <json>` posts the JSON to the operation and prints the body; it exits 1 on a status other than 200.

```bash
cat > "$WORK/post.sh" <<'SH'
#!/usr/bin/env bash
set -euo pipefail
code=$(curl -s -o /tmp/post.$$ -w '%{http_code}' -X POST -H 'content-type: application/json' -d "$2" "http://127.0.0.1:$ORGANON_PORT/api/v1/$1")
cat /tmp/post.$$; rm -f /tmp/post.$$
test "$code" = 200
SH
chmod +x "$WORK/post.sh"
```

`V` below means `jq -r .<name> $EVIDENCE/vars.json`.

```gherkin
Scenario: VAL_DEV_S09A_1 A summary and a free debate are stored with their date and unit
  # covers: SYS_STUDY_WrittenInput
  Given the seeded path
  When the learner writes a summary and a debate of the first leaf unit
  Then the history of the unit has both, each with its date, its kind and its text
```

```bash
run_val.sh VAL_DEV_S09A_1.1 -- "apiseq.py $WORK/SEED_TODAY.json --vars $EVIDENCE/vars.json"
run_val.sh VAL_DEV_S09A_1.2 -- "S=\$(jq -r .subject $EVIDENCE/vars.json); U=\$(jq -r .leaf1 $EVIDENCE/vars.json); $WORK/post.sh submit_written \"{\\\"subject_id\\\": \\\"\$S\\\", \\\"unit_id\\\": \\\"\$U\\\", \\\"kind\\\": \\\"summary\\\", \\\"text\\\": \\\"Un hidalgo vive en la Mancha.\\\", \\\"started_at\\\": \\\"2026-12-07T08:05:00-03:00\\\", \\\"seconds\\\": 120}\" | jq -e '.input_id != null'"
run_val.sh VAL_DEV_S09A_1.3 -- "S=\$(jq -r .subject $EVIDENCE/vars.json); U=\$(jq -r .leaf1 $EVIDENCE/vars.json); $WORK/post.sh submit_written \"{\\\"subject_id\\\": \\\"\$S\\\", \\\"unit_id\\\": \\\"\$U\\\", \\\"kind\\\": \\\"debate\\\", \\\"text\\\": \\\"Prefiero pedir tapas.\\\", \\\"started_at\\\": \\\"2026-12-07T08:10:00-03:00\\\", \\\"seconds\\\": 90}\" | jq -e '.input_id != null'"
run_val.sh VAL_DEV_S09A_1.4 -- "S=\$(jq -r .subject $EVIDENCE/vars.json); U=\$(jq -r .leaf1 $EVIDENCE/vars.json); $WORK/post.sh get_input_history \"{\\\"subject_id\\\": \\\"\$S\\\", \\\"unit_id\\\": \\\"\$U\\\"}\" | jq -e '[.inputs[] | select(.kind == \"summary\" or .kind == \"debate\")] | (length == 2) and (map(.kind) == [\"summary\",\"debate\"]) and all(.unit_id != null and .at != null and (.content.text | length > 0))'"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S09A_2 A test answer needs a confidence rating and stores it
  # covers: SYS_STUDY_ConfidenceRating
  Given the session of today
  When the learner answers a test item without a confidence
  Then the status is 422 with the field confidence
  When the learner answers with the confidence "sure"
  Then the history of the item shows the confidence "sure"
```

```bash
run_val.sh VAL_DEV_S09A_2.1 -- "S=\$(jq -r .subject $EVIDENCE/vars.json); X=\$(jq -r .session $EVIDENCE/vars.json); I=\$(jq -r .item3 $EVIDENCE/vars.json); ! $WORK/post.sh submit_input \"{\\\"subject_id\\\": \\\"\$S\\\", \\\"session_id\\\": \\\"\$X\\\", \\\"item_id\\\": \\\"\$I\\\", \\\"context\\\": \\\"test\\\", \\\"content\\\": {\\\"selected\\\": [1]}, \\\"started_at\\\": \\\"2026-12-07T08:12:00-03:00\\\", \\\"seconds\\\": 9}\" > $EVIDENCE/noconf.json; jq -e '.errors[0].field == \"confidence\" and .errors[0].code == \"confidence_required\"' $EVIDENCE/noconf.json"
run_val.sh VAL_DEV_S09A_2.2 -- "S=\$(jq -r .subject $EVIDENCE/vars.json); X=\$(jq -r .session $EVIDENCE/vars.json); I=\$(jq -r .item3 $EVIDENCE/vars.json); $WORK/post.sh submit_input \"{\\\"subject_id\\\": \\\"\$S\\\", \\\"session_id\\\": \\\"\$X\\\", \\\"item_id\\\": \\\"\$I\\\", \\\"context\\\": \\\"test\\\", \\\"confidence\\\": \\\"sure\\\", \\\"content\\\": {\\\"selected\\\": [1]}, \\\"started_at\\\": \\\"2026-12-07T08:12:00-03:00\\\", \\\"seconds\\\": 9}\" | jq -e '.grade.rating == 3'"
run_val.sh VAL_DEV_S09A_2.3 -- "S=\$(jq -r .subject $EVIDENCE/vars.json); I=\$(jq -r .item3 $EVIDENCE/vars.json); $WORK/post.sh get_input_history \"{\\\"subject_id\\\": \\\"\$S\\\", \\\"item_id\\\": \\\"\$I\\\"}\" | jq -e '[.inputs[] | select(.context == \"test\")] | length == 1 and .[0].confidence == \"sure\"'"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S09A_3 A new unit offers a pretest that does not change the schedule
  # covers: SYS_STUDY_Pretest
  Given the second leaf unit has no input
  When the learner opens today
  Then today has pretest entries for the items of the second unit
  When the learner answers one wrongly with the context "pretest"
  Then the item schedule is unchanged and the item is not a weak point
```

```bash
run_val.sh VAL_DEV_S09A_3.1 -- "S=\$(jq -r .subject $EVIDENCE/vars.json); U=\$(jq -r .leaf2 $EVIDENCE/vars.json); $WORK/post.sh get_today \"{\\\"subject_id\\\": \\\"\$S\\\", \\\"device\\\": \\\"computer\\\"}\" > $EVIDENCE/today.json; jq -e --arg u \"\$U\" '[.pretest[] | select(.unit_id == \$u and .context == \"pretest\")] | length >= 1' $EVIDENCE/today.json && jq -e '[.items[] | select(.context == \"pretest\")] | length == 0' $EVIDENCE/today.json"
run_val.sh VAL_DEV_S09A_3.2 -- "S=\$(jq -r .subject $EVIDENCE/vars.json); python -c \"import sqlite3,sys,json; c=sqlite3.connect(sys.argv[1]); print(json.dumps(c.execute('select item_id, fsrs_json, due, reps from item_schedule order by item_id').fetchall()))\" $ORGANON_HOME/subjects/\$S/subject.sqlite > $EVIDENCE/sched_before.json"
run_val.sh VAL_DEV_S09A_3.3 -- "S=\$(jq -r .subject $EVIDENCE/vars.json); X=\$(jq -r .session_id $EVIDENCE/today.json); P=\$(jq -r '.pretest[0].item_id' $EVIDENCE/today.json); $WORK/post.sh submit_input \"{\\\"subject_id\\\": \\\"\$S\\\", \\\"session_id\\\": \\\"\$X\\\", \\\"item_id\\\": \\\"\$P\\\", \\\"context\\\": \\\"pretest\\\", \\\"content\\\": {\\\"rating\\\": 1}, \\\"started_at\\\": \\\"2026-12-07T08:20:00-03:00\\\", \\\"seconds\\\": 5}\" | jq -e '.grade.rating == 1'"
run_val.sh VAL_DEV_S09A_3.4 -- "S=\$(jq -r .subject $EVIDENCE/vars.json); python -c \"import sqlite3,sys,json; c=sqlite3.connect(sys.argv[1]); print(json.dumps(c.execute('select item_id, fsrs_json, due, reps from item_schedule order by item_id').fetchall()))\" $ORGANON_HOME/subjects/\$S/subject.sqlite | cmp -s - $EVIDENCE/sched_before.json"
run_val.sh VAL_DEV_S09A_3.5 -- "S=\$(jq -r .subject $EVIDENCE/vars.json); A=\$(jq -r .path $EVIDENCE/vars.json); P=\$(jq -r '.pretest[0].item_id' $EVIDENCE/today.json); $WORK/post.sh get_weak_points \"{\\\"subject_id\\\": \\\"\$S\\\", \\\"path_id\\\": \\\"\$A\\\"}\" | jq -e --arg p \"\$P\" '[.items[] | select(.item_id == \$p)] | length == 0'"
```

Pass condition: each command exits 0. Command 3.4 proves that the schedule rows are byte-equal before and after the pretest answer.

```gherkin
Scenario: VAL_DEV_S09A_4 The history and the weak points come from the stored answers
  # covers: SYS_STUDY_InputHistory, SYS_STUDY_WeakPoints
  Given the session of today
  When the learner answers the choice item wrongly twice and the typed item wrongly once, at three set times
  Then the history of the choice item is in time order, each entry with its date and source link
  And the weak points list the choice item first and the typed item second
```

```bash
for t in 08:30 08:31; do run_val.sh VAL_DEV_S09A_4.c$t -- "S=\$(jq -r .subject $EVIDENCE/vars.json); X=\$(jq -r .session $EVIDENCE/vars.json); I=\$(jq -r .item3 $EVIDENCE/vars.json); $WORK/post.sh submit_input \"{\\\"subject_id\\\": \\\"\$S\\\", \\\"session_id\\\": \\\"\$X\\\", \\\"item_id\\\": \\\"\$I\\\", \\\"context\\\": \\\"review\\\", \\\"content\\\": {\\\"selected\\\": [0]}, \\\"started_at\\\": \\\"2026-12-07T$t:00-03:00\\\", \\\"seconds\\\": 7}\" | jq -e '.grade.rating == 1'"; done
run_val.sh VAL_DEV_S09A_4.t -- "S=\$(jq -r .subject $EVIDENCE/vars.json); X=\$(jq -r .session $EVIDENCE/vars.json); I=\$(jq -r .item4 $EVIDENCE/vars.json); $WORK/post.sh submit_input \"{\\\"subject_id\\\": \\\"\$S\\\", \\\"session_id\\\": \\\"\$X\\\", \\\"item_id\\\": \\\"\$I\\\", \\\"context\\\": \\\"review\\\", \\\"content\\\": {\\\"text\\\": \\\"Castilla\\\"}, \\\"started_at\\\": \\\"2026-12-07T08:32:00-03:00\\\", \\\"seconds\\\": 7}\" | jq -e '.grade.rating == 1'"
run_val.sh VAL_DEV_S09A_4.h -- "S=\$(jq -r .subject $EVIDENCE/vars.json); I=\$(jq -r .item3 $EVIDENCE/vars.json); $WORK/post.sh get_input_history \"{\\\"subject_id\\\": \\\"\$S\\\", \\\"item_id\\\": \\\"\$I\\\"}\" | jq -e '(.inputs | length == 3) and ([.inputs[].at] == ([.inputs[].at] | sort)) and all(.inputs[]; .source_link.unit_id != null and .source_link.source_id != null)'"
run_val.sh VAL_DEV_S09A_4.w -- "S=\$(jq -r .subject $EVIDENCE/vars.json); A=\$(jq -r .path $EVIDENCE/vars.json); I3=\$(jq -r .item3 $EVIDENCE/vars.json); I4=\$(jq -r .item4 $EVIDENCE/vars.json); $WORK/post.sh get_weak_points \"{\\\"subject_id\\\": \\\"\$S\\\", \\\"path_id\\\": \\\"\$A\\\"}\" | jq -e --arg a \"\$I3\" --arg b \"\$I4\" '[.items[].item_id][0:2] == [\$a, \$b] and .items[0].wrong == 2 and .items[0].answered == 3 and .items[1].wrong == 1'"
```

Pass condition: each command exits 0. The choice item has 3 answers (1 test from VAL 2, 2 reviews) and 2 wrong.

```gherkin
Scenario: VAL_DEV_S09A_5 A flagged item leaves the sessions and the scores until the agent handles it
  # covers: SYS_STUDY_ItemFlag
  Given the choice item is the first weak point
  When the learner flags it with a reason
  Then the open flags list it, today does not hold it and the weak points do not hold it
  When the agent handles the flag with the action "kept"
  Then the open flags are empty and the item is in today again after the next prebuild
```

```bash
run_val.sh VAL_DEV_S09A_5.1 -- "S=\$(jq -r .subject $EVIDENCE/vars.json); I=\$(jq -r .item3 $EVIDENCE/vars.json); $WORK/post.sh flag_item \"{\\\"subject_id\\\": \\\"\$S\\\", \\\"item_id\\\": \\\"\$I\\\", \\\"reason\\\": \\\"La opción correcta está mal.\\\"}\" | jq -r .flag_id > $EVIDENCE/flag_id.txt && test -s $EVIDENCE/flag_id.txt"
run_val.sh VAL_DEV_S09A_5.2 -- "$WORK/post.sh _test/run_jobs '{}' && S=\$(jq -r .subject $EVIDENCE/vars.json); A=\$(jq -r .path $EVIDENCE/vars.json); I=\$(jq -r .item3 $EVIDENCE/vars.json); $WORK/post.sh list_flags \"{\\\"subject_id\\\": \\\"\$S\\\", \\\"path_id\\\": \\\"\$A\\\", \\\"state\\\": \\\"open\\\"}\" | jq -e --arg i \"\$I\" '.flags | length == 1 and .[0].item_id == \$i and .[0].reason != null' && $WORK/post.sh get_today \"{\\\"subject_id\\\": \\\"\$S\\\", \\\"device\\\": \\\"computer\\\"}\" | jq -e --arg i \"\$I\" '[.items[], .pretest[] | select(.item_id == \$i)] | length == 0' && $WORK/post.sh get_weak_points \"{\\\"subject_id\\\": \\\"\$S\\\", \\\"path_id\\\": \\\"\$A\\\"}\" | jq -e --arg i \"\$I\" '[.items[] | select(.item_id == \$i)] | length == 0'"
run_val.sh VAL_DEV_S09A_5.3 -- "S=\$(jq -r .subject $EVIDENCE/vars.json); F=\$(cat $EVIDENCE/flag_id.txt); $WORK/post.sh handle_flag \"{\\\"subject_id\\\": \\\"\$S\\\", \\\"flag_id\\\": \\\"\$F\\\", \\\"action\\\": \\\"kept\\\", \\\"note\\\": \\\"La opción es correcta.\\\"}\" | jq -e '.action == \"kept\" and .handled_at != null'"
run_val.sh VAL_DEV_S09A_5.4 -- "S=\$(jq -r .subject $EVIDENCE/vars.json); A=\$(jq -r .path $EVIDENCE/vars.json); $WORK/post.sh list_flags \"{\\\"subject_id\\\": \\\"\$S\\\", \\\"path_id\\\": \\\"\$A\\\", \\\"state\\\": \\\"open\\\"}\" | jq -e '.flags | length == 0'"
run_val.sh VAL_DEV_S09A_5.5 -- "S=\$(jq -r .subject $EVIDENCE/vars.json); A=\$(jq -r .path $EVIDENCE/vars.json); I=\$(jq -r .item3 $EVIDENCE/vars.json); $WORK/post.sh _test/clock '{\"now\": \"2026-12-20T08:00:00-03:00\"}' >/dev/null && $WORK/post.sh _test/prebuild \"{\\\"subject_id\\\": \\\"\$S\\\", \\\"path_id\\\": \\\"\$A\\\"}\" >/dev/null && $WORK/post.sh get_today \"{\\\"subject_id\\\": \\\"\$S\\\", \\\"device\\\": \\\"computer\\\"}\" | jq -e --arg i \"\$I\" '[.items[] | select(.item_id == \$i)] | length >= 1'"
```

Pass condition: each command exits 0. On 2026-12-20 the choice item is due again, because its last rating was 1 on 2026-12-07.

```gherkin
Scenario: VAL_DEV_S09A_6 The unit and integration tests pass
  # covers: SYS_STUDY_WrittenInput, SYS_STUDY_ConfidenceRating, SYS_STUDY_Pretest, SYS_STUDY_InputHistory, SYS_STUDY_WeakPoints, SYS_STUDY_ItemFlag
  Given the clean clone
  When the verifier runs pytest
  Then no test fails
```

```bash
run_val.sh VAL_DEV_S09A_6 -- "python -m pytest -q tests testes"
```

Pass condition: exit 0.

After the last VAL: `serve.sh stop`.

## 8. Out of scope

- The views for these operations (S09C).
- Unit recall and spoken input (S09B).
- File inputs, rubrics and agent grades (S13C).
- Progress values (S10B), which reuse the flag filter of §3.4.
