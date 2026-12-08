# S07B: Session builder, prepared sessions, submit and grade

Wave 7. Model class: strong model (many rules meet here: device, groups, relearning, grade, record). Size: L. Slice: 7.

## 1. Goal

Build the sessions of a path ahead of time, one for the phone and one for the computer, and run them through the API without an agent.
Each answer is graded at once on the computer of the learner, stored with its grade, and updates the FSRS schedule. A wrong answer comes back later in the same session until the learner recalls it the configured number of times.

- System requirements delivered: `SYS_STUDY_RelearningCriterion`, `SYS_STUDY_ConfusableInterleave`, `SYS_STUDY_SessionPrebuild`, `SYS_STUDY_StudyOffline`, `SYS_STUDY_ExercisesAndTests`, `SYS_STUDY_AnswerFeedback` (API part), `SYS_STUDY_InputRecord`, `SYS_STUDY_DeviceNeeds` (session filter), `SYS_STUDY_AgentItems` (items in the next prepared session).
- Acceptance scenarios moved forward: `VAL_STUDY_SpacedReview`, `VAL_STUDY_PhoneSession`.

## 2. Depends on

| Step | What it gives |
|---|---|
| S07A | `organon.engine.scheduler.review`, `retrievability`; `organon.engine.rating_policy.rating_from_grade` |
| S06B | Items, `get_item_source`, the hook `after_new_version`, `add_items` |
| S06A | Paths, versions, groups (`path_group`), desired retention, deadline |
| S02D, S02E (through S06B) | `organon.plugins.catalog.item_types_for_path`; `organon.plugins.host.call_worker(plugin_id, version, method, params, timeout_s)`; `organon.plugins.host.service_available(name) -> bool`; the core item types and their input schemas |
| S02B (through S07A) | `organon.engine.grade.recipes.grade` |
| S01A | Job runner, clock, test operations |

## 3. Architecture slice

Components: `CMP_SessionBuilder`, `CMP_GradeService`, `CMP_InputRecorder`, `CMP_Scheduler` (used), `CMP_JobRunner` (used).
Read first: [learning-engine.md §2, §4, §5, §6](../../architecture/learning-engine.md), [web-interface.md §5](../../architecture/web-interface.md), README [§8.1](../README.md#81-interface-ledger) (rows `get_today`, `get_session`, `submit_input`), [protocol §7.3 SEED_SESSION](../verification-protocol.md#73-seeds).

```mermaid
flowchart TB
    change[Path or item change, or the nightly timer] --> job[prebuild job]
    job --> build[build_session: device, due reviews, agent items, new items, groups]
    build --> store[prepared_session rows: phone and computer, state ready]
    store --> today[get_today: one read, a session row, the item list]
    today --> submit[submit_input: validate, grade, rating, schedule, store]
    submit --> queue[Session queue: relearning re-insert or remove]
    queue --> next[Response: grade, correct answer, source link, next item]
```

### 3.1 Pure session builder: `organon/engine/session_builder.py`

```text
Device = Literal["phone", "computer"]
DEVICE_CAPABILITIES = {"computer": {"microphone", "camera", "midi", "keyboard", "wide-screen"},
                       "phone": {"microphone", "camera"}}
Candidate(item_id, unit_id, unit_ordinal, created_at, is_new: bool, due: datetime | None,
          retrievability: float | None, needs_devices: frozenset[str], needs_services: frozenset[str],
          unit_started: bool)
Group(group_id, kind, member_kind, members: tuple[str, ...])
SessionEntry(item_id, unit_id, context: Literal["review"], is_new: bool)
build_session(candidates, device, groups, day_end: datetime, new_limit: int,
              services: frozenset[str]) -> list[SessionEntry]
```

Rules, in this order:

| Step | Rule | Requirement |
|---|---|---|
| 1. Device | Keep a candidate only when `needs_devices ⊆ DEVICE_CAPABILITIES[device]` and `needs_services ⊆ services` | `SYS_STUDY_DeviceNeeds` |
| 2. Due reviews | Candidates with `is_new == False` and `due <= day_end`, ordered by `retrievability` ascending, then `item_id` | `SYS_STUDY_ItemFsrs` |
| 3. Agent items | New candidates of units with `unit_started == True`, ordered by `unit_ordinal`, then `created_at`, then `item_id` | `SYS_STUDY_AgentItems` |
| 4. New units | New candidates of units with `unit_started == False`, same order. Steps 3 and 4 together take at most `new_limit` items | `SYS_STUDY_NewContentFromCapacity` (later S11A sets `new_limit`) |
| 5. Groups | For each group: remove its entries from the list (members are units or items by `member_kind`), then put them back as one block at the index of the first removed entry. Inside the block, take entries round-robin over the members in the member order of the group; each member keeps the relative order of its entries | `SYS_STUDY_ConfusableInterleave` |

A unit is started when one of its items has an `item_schedule` row. The builder is a pure function: no database, no clock.
`new_limit` comes from the parameter `new_items_per_day` in `param` (default 20).

### 3.2 Prepared sessions and the prebuild job: `organon/engine/prebuild.py`

| Rule | Detail | Requirement |
|---|---|---|
| Job kind | `prebuild` with `{"path_id", "days": ["YYYY-MM-DD", ...]}`. For each day and each device it loads the candidates, calls `build_session`, and replaces the `prepared_session` row of (`path_id`, `day`, `device`) when its state is `ready`. A row in the state `started` is not replaced | `SYS_STUDY_SessionPrebuild` |
| Stored content | `items_json`: list of `{"item_id", "unit_id", "context", "is_new"}` in order, plus `media` links (empty until S14C). `built_at` = clock now | `SYS_STUDY_SessionPrebuild` |
| Nightly | A timer thread starts with the server and checks every 10 minutes; after 03:00 local time it submits a `prebuild` job for tomorrow when the active path has no `ready` row for tomorrow | `SYS_STUDY_SessionPrebuild` |
| Stale | A prepared session is valid only for its own day and only until the next input that changes the schedule. `submit_input` with a `review` or `test` input that updates `item_schedule` sets every `ready` row of the path to `stale`. The nightly job and `get_today` build a `stale` row again; `get_today` uses only the row of the clock date | `SYS_STUDY_SessionPrebuild` |
| After changes | The hook `after_new_version` and the operations `add_items`, `update_item`, `retire_item` submit a `prebuild` job for today and tomorrow (clock dates) | `SYS_STUDY_AgentItems` |
| Test operation | `_test/prebuild` `{"subject_id", "path_id"}` runs the same work for today at once and returns `{"prepared_ids"}` (one per device) | |

### 3.3 Operations

| Operation | Who | Writes | Input | Output |
|---|---|---|---|---|
| `get_today` | W | yes | `{"subject_id", "device": "phone" or "computer"}` | `{"session_id", "prepared_id", "path_id", "items": [session_item], "tasks": [{"task_kind", "ref_id", "minutes"}]}` |
| `get_session` | W | no | `{"subject_id", "session_id"}` | Same shape as `get_today`, with the remaining items |
| `get_answer` | W | no | `{"subject_id", "session_id", "item_id"}` | `{"item_id", "answer": {}, "source_link": {"item_id", "unit_id", "source_id"}}`. Only for self-rated types; for other types 409 `answer_after_submit` |
| `open_item` | W | yes | `{"subject_id", "item_id", "context": "test" or "practice", "device": "phone" or "computer"}` | `{"session_id", "item": session_item}`. It opens a session of the active path with this one item, for the item view `#/item/<item_id>`. 404 `unknown_item`; 409 `item_not_in_session` when the item is retired or has an open flag |
| `submit_input` | W | yes | `{"subject_id", "session_id", "item_id", "context": "review" or "test" or "practice", "content": {}, "confidence"?: "sure" or "not_sure", "started_at", "seconds"}` | `{"input_id", "grade": {"grader", "score", "rating", "feedback"}, "correct_answer", "source_link": {"item_id", "unit_id", "source_id"}, "requeued": bool, "next_item": session_item or null}` |

`session_item` = `{"item_id", "type", "body", "view_url", "media": [], "context", "unit_id", "self_rated": bool}`. The answer is never in a `session_item`.

`get_today` rules: the active path from `registry.json`; `day` = clock date. When a session of the prepared row of (`path`, `day`, `device`) has no `ended_at`, return it with its remaining queue. Else, when no prepared row exists, build it at once; then create a `session` row and set the prepared row to `started`. The call reads one prepared row and the item rows of its list; it runs no grade and no plugin.

`submit_input` rules:

| Step | Rule | Requirement |
|---|---|---|
| 1. Check | For the context `review`, the item is in the queue of the session. For the contexts `test`, `pretest` and `practice`, the item is any active item without an open flag in the path of the session (the item view `#/item/<item_id>` and later steps use this). Else 409 `item_not_in_session`. `content` is valid against the input schema of the type; else 422 `schema_violation` with `field` `content.<path>` | `SYS_STUDY_ExercisesAndTests` |
| 2. Grade | Recipe of the type: `recipes.grade(...)`, grader `rule`. Worker of the type: `call_worker(..., "grade", {"body", "answer", "input"}, 10)`, grader `plugin`. Self-rated type: `content.rating` 1 to 4, score `(rating - 1) / 3`, grader `self`. No call waits for an agent | `SYS_STUDY_ExercisesAndTests`, `SYS_STUDY_StudyOffline` |
| 3. Rating | `rating_from_grade(score, self_rating, fail_below, pass_at)` with the thresholds of the type | `SYS_STUDY_GradedRating` |
| 4. Schedule | Only the first input of the item in this session, and only for the contexts `review` and `test`: `review(state, rating, now, path retention, path deadline)`; upsert `item_schedule` | `SYS_STUDY_ItemFsrs` |
| 5. Store | One transaction: an `input` row and a `grade` row. Inputs and grades are never updated | `SYS_STUDY_InputRecord` |
| 6. Relearning | Correct means rating ≥ 2. On a wrong answer the item needs `relearn_new` (3) correct answers when it was new at the session start, else `relearn_review` (1). Each answer of an item that still needs correct answers counts down on a correct answer. While the count is above 0, the item goes back in the queue after 3 other items, or at the end when fewer than 3 other items remain; `requeued` is true. Else it leaves the queue. Both counts are parameters in `param` | `SYS_STUDY_RelearningCriterion` |
| 7. Response | `correct_answer` = the answer of the item; `feedback` = the feedback of the grade; `source_link` = the unit and the source of the item; `next_item` = the head of the queue. An empty queue sets `session.ended_at` | `SYS_STUDY_AnswerFeedback` |

### 3.4 Tables (migration `0710_sessions.sql`)

| Table | Columns |
|---|---|
| `item_schedule` | as [data-model.md §2.3](../../architecture/data-model.md); primary key `item_id` |
| `prepared_session` | as data-model §2.3, plus `CHECK (device IN ('phone','computer'))`, `CHECK (state IN ('ready','started','stale'))`, unique (`path_id`, `day`, `device`) |
| `session` | as data-model §2.3, plus `queue_json TEXT` (remaining items with their relearning counts and `is_new`) |
| `input` | as data-model §2.3; `CHECK (context IN ('review','test','pretest','practice'))`; `kind` is `answer` or `self_rating` in this step (a `StrEnum` that later steps extend, so no SQL check on `kind`) |
| `grade` | as data-model §2.3; `CHECK (grader IN ('rule','plugin','self','agent'))` |

### 3.5 Must not change

The scheduler and rating policy of S07A, the grade library of S02B, the item and path operations (only the hooks call the prebuild), the shapes of the ledger, `pscpp/`, `tools/verify/`, `tests/fixtures/corpus/`.

## 4. Frameworks and libraries

fsrs 6.3.4 (through S07A), jsonschema 4.26.0, pydantic 2.14.4, fastapi 0.165.1. No new package.

## 5. Files to create or change

```text
organon/engine/session_builder.py
organon/engine/prebuild.py
organon/engine/grade_service.py      grade_input(conn, item, type_info, content) -> GradeResult and grader
organon/engine/recorder.py           store_input(conn, ...) -> input_id
organon/engine/session_queue.py      apply_answer(queue, item_id, correct, relearn_new, relearn_review) -> (queue, requeued)
organon/ops/study.py                 get_today, get_session, get_answer, submit_input
organon/ops/testing.py               _test/prebuild
organon/paths/hooks.py               submit prebuild after a new version
organon/items/bank.py                submit prebuild after item changes
organon/store/migrations/0710_sessions.sql
tests/unit/engine/test_session_builder.py
tests/unit/engine/test_session_queue.py
tests/integration/test_study_api.py
tests/integration/test_prebuild.py
```

## 6. Tests to write first

| Test | Proves |
|---|---|
| `test_session_builder.py::test_phone_drops_wide_screen_items` | A candidate that needs `wide-screen` is in the computer list and not in the phone list |
| `test_session_builder.py::test_missing_service_drops_item` | A candidate that needs a service that is not available is dropped on both devices |
| `test_session_builder.py::test_due_reviews_lowest_retrievability_first` | Retrievabilities 0.9, 0.5, 0.7 give the order 0.5, 0.7, 0.9 |
| `test_session_builder.py::test_new_limit` | 30 new candidates and `new_limit` 20 give 20 entries |
| `test_session_builder.py::test_confusable_block_round_robin` | Units u1 (4 items) and u2 (1 item) in one group give the unit order u1, u2, u1, u1, u1 in one block; without the group, u1, u1, u1, u1, u2 |
| `test_session_queue.py::test_wrong_new_item_needs_three_correct` | A new item answered wrong, then right three times, is requeued three times and leaves on the third correct answer |
| `test_session_queue.py::test_wrong_reviewed_item_needs_one_correct` | A reviewed item answered wrong, then right once, leaves the queue |
| `test_session_queue.py::test_reinsert_after_three_others` | In a queue of 6, a wrong item goes to index 3 of the remaining items; in a queue with 2 others it goes to the end |
| `test_study_api.py::test_submit_self_rated_updates_schedule_once` | A flashcard rated 3 makes one `item_schedule` row with `due` after now; a second input of it in the same session does not change the row |
| `test_study_api.py::test_choice_wrong_gives_feedback_and_correct_answer` | `choice@1` with a wrong option gives score 0, rating 1, the correct answer, the source link and `requeued` true |
| `test_study_api.py::test_get_answer_refused_for_graded_type` | `get_answer` on a `choice@1` item gives 409 `answer_after_submit` |
| `test_study_api.py::test_open_item_gives_one_item_session` | `open_item` on an active item gives a `session_id` and the session item; `submit_input` with that session and the context `test` stores an input with the context `test` |
| `test_study_api.py::test_input_and_grade_rows_complete` | The `input` row has kind, content, started time, seconds, item, unit, context; the `grade` row has grader, score, rating |
| `test_prebuild.py::test_add_items_triggers_prebuild` | After `add_items`, the job runner has a `prebuild` job, and after it runs the ready session lists the new item |
| `test_prebuild.py::test_started_session_not_replaced` | A prebuild after `get_today` leaves the started row unchanged |

## 7. VALs

Setup: [protocol §3](../verification-protocol.md#3-setup-from-a-clean-clone) with `STEP=S07B`, then:

```bash
serve.sh start
api() { curl -s -X POST -H 'content-type: application/json' -d "$2" "http://127.0.0.1:$ORGANON_PORT/api/v1/$1"; }
apis() { curl -s -o "$EVIDENCE/last.json" -w '%{http_code}' -X POST -H 'content-type: application/json' -d "$2" "http://127.0.0.1:$ORGANON_PORT/api/v1/$1"; }
sql() { python -c "import sqlite3,sys,json; print(json.dumps(sqlite3.connect(sys.argv[1]).execute(sys.argv[2]).fetchall()))" "$ORGANON_HOME/subjects/$1/subject.sqlite" "$2"; }
export -f api apis sql
seed() { local n=$1; shift; for s in SEED_SUBJECT SEED_CORPUS SEED_PATH SEED_ITEMS "$@"; do apiseq.py "$WORK/$s.json" --vars "$EVIDENCE/$n.vars.json" || return 1; done; }
V() { jq -r ".$2" "$EVIDENCE/$1.vars.json"; }
cat > "$WORK/SEED_SESSION.json" <<'JSON'
{"steps": [
  {"op": "_test/clock", "body": {"now": "2026-12-07T08:00:00-03:00"}},
  {"op": "_test/prebuild", "body": {"subject_id": "${subject}", "path_id": "${path}"}, "expect": ".prepared_ids | length == 2"}
]}
JSON
```

`seed <name> [extra seeds]` makes a new subject with its own variable file `$EVIDENCE/<name>.vars.json`. The seeds are the JSON of [protocol §7.3](../verification-protocol.md#73-seeds), saved to `$WORK/<seed name>.json`. No agent process runs in any VAL: only the server.

```gherkin
Scenario: VAL_DEV_S07B_1 Sessions are prepared and stored before the learner opens them
  # covers: SYS_STUDY_SessionPrebuild, SYS_STUDY_AgentItems
  Given a path with the 5 items of SEED_ITEMS
  When the verifier runs SEED_SESSION
  Then two prepared sessions exist for 2026-12-07, one per device, each with the 5 items in path order and the state ready
```

```bash
seed a SEED_SESSION
S=$(V a subject); L1=$(V a leaf1); L2=$(V a leaf2)
run_val.sh VAL_DEV_S07B_1 -- "sql $S \"select device, state, day, items_json from prepared_session order by device\" | jq -e 'length == 2 and (map(.[0]) == [\"computer\", \"phone\"]) and all(.[1] == \"ready\" and .[2] == \"2026-12-07\") and all(.[3] | fromjson | map(.unit_id) == [\"$L1\", \"$L1\", \"$L1\", \"$L1\", \"$L2\"])'"
```

Pass condition: exit 0.

```gherkin
Scenario: VAL_DEV_S07B_2 A self-rated card is graded and scheduled at once, with feedback
  # covers: SYS_STUDY_ExercisesAndTests, SYS_STUDY_AnswerFeedback, SYS_STUDY_InputRecord, SYS_STUDY_StudyOffline
  Given the prepared sessions of VAL_DEV_S07B_1 and no agent
  When the learner opens today on the computer, asks for the answer of the first card and rates it 3
  Then the answer and the source link come back
  And the response has a self grade with rating 3, the correct answer, the source link and the next item
  And one input row and one grade row are stored, and the card is due after now
```

```bash
I1=$(V a item1)
api get_today "{\"subject_id\": \"$S\", \"device\": \"computer\"}" > "$EVIDENCE/today.json"
SID=$(jq -r .session_id "$EVIDENCE/today.json")
run_val.sh VAL_DEV_S07B_2.1 -- "jq -e '.items[0].item_id == \"$I1\" and .items[0].self_rated == true and (.items[0] | has(\"answer\") | not) and (.items | length) == 5' $EVIDENCE/today.json"
run_val.sh VAL_DEV_S07B_2.2 -- "api get_answer '{\"subject_id\": \"$S\", \"session_id\": \"$SID\", \"item_id\": \"$I1\"}' | jq -e '.answer.back == \"En un lugar de la Mancha\" and .source_link.unit_id == \"$L1\"'"
run_val.sh VAL_DEV_S07B_2.3 -- "api submit_input '{\"subject_id\": \"$S\", \"session_id\": \"$SID\", \"item_id\": \"$I1\", \"context\": \"review\", \"content\": {\"rating\": 3}, \"started_at\": \"2026-12-07T08:00:05-03:00\", \"seconds\": 7}' | tee $EVIDENCE/submit1.json | jq -e '.grade.grader == \"self\" and .grade.rating == 3 and .correct_answer.back == \"En un lugar de la Mancha\" and .source_link.unit_id == \"$L1\" and (.source_link.source_id | length) > 0 and .requeued == false and .next_item.item_id != \"$I1\"'"
run_val.sh VAL_DEV_S07B_2.4 -- "sql $S \"select i.kind, i.context, i.seconds, i.unit_id, g.grader, g.rating, s.due > '2026-12-08' from input i join grade g on g.input_id = i.id join item_schedule s on s.item_id = i.item_id where i.item_id = '$I1'\" | jq -e '. == [[\"self_rating\", \"review\", 7, \"$L1\", \"self\", 3, 1]]'"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S07B_3 A wrong new answer comes back after 3 other items until it is right 3 times
  # covers: SYS_STUDY_RelearningCriterion, SYS_STUDY_ExercisesAndTests, SYS_STUDY_AnswerFeedback
  Given the session of VAL_DEV_S07B_2 with the remaining items item2, item3, item4, item5
  When the learner answers the choice item3 wrong
  Then the grade is rule, score 0, rating 1, with feedback and the correct option, and item3 is requeued after the other 3 items
  When the learner answers item3 right three times
  Then it is requeued twice and leaves the queue on the third correct answer
  And item3 has 4 inputs and its schedule was updated once
```

```bash
I3=$(V a item3)
sub() { api submit_input "{\"subject_id\": \"$S\", \"session_id\": \"$SID\", \"item_id\": \"$I3\", \"context\": \"review\", \"content\": {\"selected\": [$1]}, \"started_at\": \"2026-12-07T08:01:00-03:00\", \"seconds\": 5}"; }
export -f sub; export S SID I3
run_val.sh VAL_DEV_S07B_3.1 -- "sub 0 | jq -e '.grade.grader == \"rule\" and .grade.score == 0 and .grade.rating == 1 and (.grade.feedback | length) > 0 and .correct_answer.correct == [1] and .requeued == true'"
run_val.sh VAL_DEV_S07B_3.2 -- "api get_session '{\"subject_id\": \"$S\", \"session_id\": \"$SID\"}' | jq -e '[.items[].item_id] | index(\"$I3\") == 3 and length == 4'"
run_val.sh VAL_DEV_S07B_3.3 -- "sub 1 | jq -e '.requeued == true' && sub 1 | jq -e '.requeued == true' && sub 1 | jq -e '.requeued == false'"
run_val.sh VAL_DEV_S07B_3.4 -- "api get_session '{\"subject_id\": \"$S\", \"session_id\": \"$SID\"}' | jq -e '[.items[].item_id] | index(\"$I3\") == null'"
run_val.sh VAL_DEV_S07B_3.5 -- "sql $S \"select (select count(*) from input where item_id = '$I3'), (select reps from item_schedule where item_id = '$I3')\" | jq -e '. == [[4, 1]]'"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S07B_4 A typed answer is graded by its rule
  # covers: SYS_STUDY_ExercisesAndTests, SYS_STUDY_InputRecord
  Given the same session
  When the learner types "Mancha" for item4
  Then the grade is rule with score 1 and rating 3
```

```bash
I4=$(V a item4)
run_val.sh VAL_DEV_S07B_4 -- "api submit_input '{\"subject_id\": \"$S\", \"session_id\": \"$SID\", \"item_id\": \"$I4\", \"context\": \"review\", \"content\": {\"text\": \"Mancha\"}, \"started_at\": \"2026-12-07T08:02:00-03:00\", \"seconds\": 4}' | jq -e '.grade.grader == \"rule\" and .grade.score == 1 and .grade.rating == 3'"
```

Pass condition: exit 0.

```gherkin
Scenario: VAL_DEV_S07B_5 A phone session has only the items that the phone can run
  # covers: SYS_STUDY_DeviceNeeds
  Given an item type made from the kit template that needs a wide screen, installed and enabled for the path
  And one item of that type
  When the sessions of the next day are prepared
  Then the computer session has the item and the phone session does not
```

```bash
P=$(V a path); P1=$(V a p1)
( cd "$WORK" && organon plugin new --kind item-type --id wide-card )
jq '.needs.devices = ["wide-screen"]' "$WORK/wide-card/plugin.json" > "$WORK/m.json" && mv "$WORK/m.json" "$WORK/wide-card/plugin.json"
FX=$(for f in $(find "$WORK/wide-card/fixtures" -name '*.json' | sort); do jq -e 'has("body") and has("answer")' "$f" > /dev/null 2>&1 && echo "$f" && break; done)
run_val.sh VAL_DEV_S07B_5.1 -- "organon plugin check $WORK/wide-card && api install_plugin '{\"source_path\": \"$WORK/wide-card\"}' | jq -e '.state == \"confirmed\"' && api enable_plugin '{\"subject_id\": \"$S\", \"path_id\": \"$P\", \"plugin_id\": \"wide-card\", \"major\": 1}' | jq -e '.enabled | map(.plugin_id) | index(\"wide-card\") != null'"
run_val.sh VAL_DEV_S07B_5.2 -- "jq -c --arg s $S --arg p $P --arg u $L1 --arg pa $P1 '{subject_id: \$s, path_id: \$p, items: [{type: \"wide-card@1\", unit_id: \$u, body: .body, answer: .answer, citations: [{passage_id: \$pa, quote: \"En un lugar de la Mancha\"}]}]}' $FX > $WORK/wide-item.json && curl -sf -X POST -H 'content-type: application/json' -d @$WORK/wide-item.json http://127.0.0.1:$ORGANON_PORT/api/v1/add_items | tee $EVIDENCE/wide.json | jq -e '.item_ids | length == 1'"
WI=$(jq -r '.item_ids[0]' "$EVIDENCE/wide.json")
run_val.sh VAL_DEV_S07B_5.3 -- "api _test/clock '{\"now\": \"2026-12-08T08:00:00-03:00\"}' && api _test/prebuild '{\"subject_id\": \"$S\", \"path_id\": \"$P\"}' && api get_today '{\"subject_id\": \"$S\", \"device\": \"computer\"}' | jq -e '[.items[].item_id] | index(\"$WI\") != null' && api get_today '{\"subject_id\": \"$S\", \"device\": \"phone\"}' | jq -e '[.items[].item_id] | index(\"$WI\") == null and length > 0'"
```

Pass condition: each command exits 0. The template of S02A has no server part, so the install gives the state `confirmed`.

```gherkin
Scenario: VAL_DEV_S07B_6 Items of a confusable group are mixed in one block
  # covers: SYS_STUDY_ConfusableInterleave
  Given a new subject with SEED_ITEMS, where leaf1 has 4 items and leaf2 has 1 item
  When the agent puts a new path version that marks leaf1 and leaf2 as one confusable group
  And the sessions are prepared
  Then the unit order of the computer session is leaf1, leaf2, leaf1, leaf1, leaf1
```

```bash
api _test/clock_reset '{}' > /dev/null
seed g
GS=$(V g subject); GP=$(V g path); GL1=$(V g leaf1); GL2=$(V g leaf2)
GDOC=$(api get_path "{\"subject_id\": \"$GS\", \"path_id\": \"$GP\"}" | jq -c --arg a "$GL1" --arg b "$GL2" '{schema_version: 1, id: .path_id, title, goal, time_target, units: [.units[].unit_id], groups: [{group_id: "past", kind: "confusable", member_kind: "unit", members: [$a, $b]}]}')
run_val.sh VAL_DEV_S07B_6 -- "api put_path '{\"subject_id\": \"$GS\", \"document\": $GDOC}' | jq -e '.version == 2' && api _test/clock '{\"now\": \"2026-12-07T08:00:00-03:00\"}' > /dev/null && api _test/prebuild '{\"subject_id\": \"$GS\", \"path_id\": \"$GP\"}' > /dev/null && api get_today '{\"subject_id\": \"$GS\", \"device\": \"computer\"}' | jq -e '[.items[].unit_id] == [\"$GL1\", \"$GL2\", \"$GL1\", \"$GL1\", \"$GL1\"]'"
```

Pass condition: exit 0. VAL_DEV_S07B_1 shows the order without the group: leaf1 four times, then leaf2.

```gherkin
Scenario: VAL_DEV_S07B_7 Items that the agent adds go into the next prepared session
  # covers: SYS_STUDY_AgentItems, SYS_STUDY_SessionPrebuild
  Given a new subject with prepared sessions from SEED_SESSION that the learner has not opened
  When the agent adds one more card on leaf1 and the queued jobs run
  Then the computer session of today lists the new card
```

```bash
api _test/clock_reset '{}' > /dev/null
seed n SEED_SESSION
NS=$(V n subject); NP=$(V n path); NL1=$(V n leaf1); NP1=$(V n p1)
api add_items "{\"subject_id\": \"$NS\", \"path_id\": \"$NP\", \"items\": [{\"type\": \"flashcard@1\", \"unit_id\": \"$NL1\", \"body\": {\"front\": \"¿Quién vivía en la Mancha?\"}, \"answer\": {\"back\": \"Un hidalgo\"}, \"citations\": [{\"passage_id\": \"$NP1\", \"quote\": \"no ha mucho tiempo que vivía un hidalgo\"}]}]}" > "$EVIDENCE/new-item.json"
NI=$(jq -r '.item_ids[0]' "$EVIDENCE/new-item.json")
run_val.sh VAL_DEV_S07B_7 -- "api _test/run_jobs '{}' > /dev/null && api get_today '{\"subject_id\": \"$NS\", \"device\": \"computer\"}' | jq -e '[.items[].item_id] | index(\"$NI\") != null'"
```

Pass condition: exit 0.

```gherkin
Scenario: VAL_DEV_S07B_8 Bad inputs are refused with typed errors
  # covers: SYS_STUDY_ExercisesAndTests
  Given the session of the subject of VAL_DEV_S07B_7
  When the learner submits a choice content with a string, and an item that is not in the session
  Then the first gives 422 schema_violation on a content field and the second gives 409 item_not_in_session
  And get_answer on a choice item gives 409 answer_after_submit
```

```bash
NSID=$(api get_today "{\"subject_id\": \"$NS\", \"device\": \"computer\"}" | jq -r .session_id)
NI3=$(V n item3)
run_val.sh VAL_DEV_S07B_8.1 -- "test \$(apis submit_input '{\"subject_id\": \"$NS\", \"session_id\": \"$NSID\", \"item_id\": \"$NI3\", \"context\": \"review\", \"content\": {\"selected\": \"one\"}, \"started_at\": \"2026-12-07T08:00:00-03:00\", \"seconds\": 1}') = 422 && jq -e '.errors[0].code == \"schema_violation\" and (.errors[0].field | startswith(\"content\"))' $EVIDENCE/last.json"
run_val.sh VAL_DEV_S07B_8.2 -- "test \$(apis submit_input '{\"subject_id\": \"$NS\", \"session_id\": \"$NSID\", \"item_id\": \"i-000000000000\", \"context\": \"review\", \"content\": {}, \"started_at\": \"2026-12-07T08:00:00-03:00\", \"seconds\": 1}') = 409 && jq -e '.errors[0].code == \"item_not_in_session\"' $EVIDENCE/last.json"
run_val.sh VAL_DEV_S07B_8.3 -- "test \$(apis get_answer '{\"subject_id\": \"$NS\", \"session_id\": \"$NSID\", \"item_id\": \"$NI3\"}') = 409 && jq -e '.errors[0].code == \"answer_after_submit\"' $EVIDENCE/last.json"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S07B_9 The unit and integration tests pass
  # covers: SYS_STUDY_RelearningCriterion, SYS_STUDY_ConfusableInterleave, SYS_STUDY_DeviceNeeds
  When the verifier runs pytest
  Then no test fails
```

```bash
run_val.sh VAL_DEV_S07B_9 -- "python -m pytest -q tests testes"
```

Pass condition: exit 0.

After the last VAL: `api _test/clock_reset '{}'` and `serve.sh stop`.

## 8. Out of scope

- The browser views of the session (S07D).
- Pretests, test context selection, confidence views, flags (S09A, S09C).
- Speech files for narrations in the session (S08B), media links and variants (S14C), skill groups of items (S14C reuses step 5).
- The number of new items from the time budget (S11A replaces `new_items_per_day`).
- Unit recalls in the session (S09B).
