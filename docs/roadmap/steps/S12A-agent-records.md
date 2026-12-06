# S12A: Records for the agent and the agent guide

Wave 10. Model class: low-budget implementer (read operations and one Markdown guide). Size: M. Slice: 12.

## 1. Goal

Give the agent the full record of a subject and of the learner through the API, the changes since a given time, and a plain-text guide (`AGENT_GUIDE.md`) with the workflows of [agent-api.md §4](../../architecture/agent-api.md).
After this step an agent reads the corpus, the goal, the inputs and the progress, writes items on the weak points, and the learner sees them in the next prepared session.

- System requirements delivered: `SYS_STUDY_SubjectRecordApi`, `SYS_STUDY_LearnerRecordApi`, `SYS_STUDY_RecordsSince`, `SYS_STUDY_AgentGuide`, `SYS_STUDY_ApiOperations` (the record operations).
- Acceptance scenario that passes end to end after this step: `VAL_STUDY_AgentReadsRecords`.

## 2. Depends on

| Step | What it gives |
|---|---|
| S09A | `input` rows with contexts and confidence, `item_flag`, `list_flags`, `get_input_history`, `get_weak_points` |
| S10B | `get_progress` and its query functions in `organon/progress/` |
| S10A | `get_time_details` and its function `organon/time/details.py: time_details(conn, path_id, from_day, to_day)` |
| S07B (through S09A) | `get_today`, `submit_input`, `_test/prebuild`, the agent items rule of the session builder (`SYS_STUDY_AgentItems`) |
| S06A, S06B, S03A, S03B (through S07B) | `path`, `path_version`, `item` (with `version`, `status`), `source`, `unit`, `list_sources`, `get_outline` |

## 3. Architecture slice

Component: `CMP_Records` and `CMP_AgentGuide` ([components-and-allocation.md](../../architecture/components-and-allocation.md)).
Read first: [agent-api.md §2.6 and §4](../../architecture/agent-api.md).

### 3.1 Modules

| Module | Public interface |
|---|---|
| `organon/records/subject_record.py` | `subject_record(conn, registry, subject_id) -> SubjectRecord` |
| `organon/records/learner_record.py` | `learner_record(conn, path_id, now, limit, cursor) -> LearnerRecord`; it calls the functions of S09A (history, weak points), S10B (progress) and S10A (time details) and the scheduler `retrievability` of S07A. It adds no new rule |
| `organon/records/since.py` | `records_since(conn, path_id, since: datetime, limit, cursor) -> RecordsSince` |
| `organon/records/cursor.py` | `encode(at: str, row_id: str) -> str`, `decode(cursor) -> tuple[str, str]`: base64url of a JSON pair; the order of every list is `(at, id)` ascending |
| `organon/ops/records.py` | The three operations below |
| `AGENT_GUIDE.md` (repository root) | The guide of §3.3 |
| `tests/contract/test_agent_guide.py` | The guide contract test |

### 3.2 Operations

All three: who A; writes no row. Errors: `unknown_subject`, `unknown_path` (404); a `since` without a time zone gives 422 with `field` `since`.

**`get_subject_record`**

Input: `{"subject_id": str}`.
Output:

```json
{
  "subject": {"subject_id": "s-1a2b3c4d", "title": "Spanish", "language": "es"},
  "sources": [{"source_id": "...", "title": "...", "type": "text", "language": "es", "origin_url": null, "origin_path": "...", "entered_at": "...", "sha256": "...", "bytes": 0, "license_note": null, "ingest_state": "done"}],
  "units": {"count": 0, "leaf_count": 0, "by_source": [{"source_id": "...", "units": 0, "leaves": 0, "words": 0, "seconds": 0}]},
  "paths": [{"path_id": "...", "title": "...", "goal": "...", "deadline": null, "current_version": 1, "unit_ids": ["..."], "active": true}]
}
```

`sources[]` has the shape of the `list_sources` entries (S03A). The full unit tree stays in `get_outline`; this record gives counts, so it stays small.

**`get_learner_record`**

Input: `{"subject_id": str, "path_id": str, "limit": int = 200 (1 to 500), "cursor": str or null}`.
Output:

```json
{
  "path": {"path_id": "...", "title": "...", "goal": "travel", "deadline": null, "desired_retention": 0.9, "time_target": {"valid_from": "2026-12-01", "minutes": {"mon": 30}}},
  "inputs": [{"input_id": "...", "item_id": "...", "unit_id": "...", "kind": "answer", "context": "review", "content": {}, "files": [], "at": "...", "seconds": 10, "confidence": null, "grades": [{"grader": "rule", "score": 1.0, "rating": 3, "criteria": null, "comment": null}], "source_link": {"item_id": "...", "unit_id": "...", "source_id": "..."}}],
  "next_cursor": null,
  "progress": {"parts": []},
  "review_states": [{"item_id": "...", "due": "...", "stability": 1.2, "difficulty": 5.1, "reps": 1, "lapses": 0, "retrievability": 0.93}],
  "unit_states": [{"unit_id": "...", "due": "...", "last_recall": "..."}],
  "study_time": {"days": [{"day": "2026-12-01", "target_minutes": 30, "actual_minutes": 15}]},
  "weak_points": [{"item_id": "...", "wrong": 2, "answered": 3}],
  "open_flags": [{"flag_id": "...", "item_id": "...", "reason": "...", "flagged_at": "..."}]
}
```

- `inputs[]` has the shape of `get_input_history` (S09A), in time order, paged.
- `progress` is the output of `get_progress` (S10B).
- `retrievability` is `retrievability(card, now)` of S07A, rounded to 0.01.
- `study_time.days` covers the 28 days before today.
- `weak_points` is `get_weak_points` for the path with `limit` 20.

**`get_records_since`**

Input: `{"subject_id": str, "path_id": str, "since": "<ISO time with offset>", "limit": int = 200, "cursor": str or null}`.
Output: `{"inputs": [history entry], "flags": [list_flags entry], "path_changes": [{"version", "submitted_at"}], "item_changes": [{"item_id", "version", "status", "at"}], "next_cursor"}`.
Each list holds only rows with a time strictly after `since`. Inputs use `started_at`; flags use `flagged_at` or `handled_at`; path changes use `path_version.submitted_at`; item changes use `item.created_at` of each version. The cursor pages the `inputs` list; the other lists are short and come whole on the first page.

### 3.3 The agent guide

`AGENT_GUIDE.md` is plain Markdown in English, for any agent of any vendor. It has these sections, with these exact headings:

1. `## Find the server` — the URL `http://127.0.0.1:<port>`, `GET /api/v1/health`, `GET /api/v1/openapi.json`, the route rule `POST /api/v1/<operation>`, the error shape, jobs and `get_job`, and `organon api <operation> --json` for agents that prefer a shell.
2. `## Collect a corpus` — `create_subject`, `add_source`, `get_job`, `get_ingest_report`, `edit_structure`.
3. `## Design a path` — `get_outline`, `get_unit`, `put_unit_card`, `related_units`, `search`, `get_path_schema`, `put_path`.
4. `## Write material` — `get_item_types`, `get_unit`, `verify_citation`, `add_items` with citations, `put_narration`.
5. `## Continue later` — `get_records_since`, `get_learner_record`, `get_subject_record`, `list_flags`, `handle_flag`, `get_weak_points`, `get_review_queue`, `put_agent_grade`.
6. `## Add a tool` — the plugin kit: `organon plugin new`, `organon plugin check`, `install_plugin`, the confirmation of a server part by the learner ([decision 0016](../../decisions/0016-plugin-isolation.md)), `enable_plugin`, `list_plugins`.
7. `## Rules` — cite passages with exact quotes; read a full leaf unit before its items; never write outside the API; never change the raw corpus; no write through the private network.
8. `## Operations used` — one line per operation that the guide names, in the form `` - `operation_name` ``, in alphabetic order, and nothing else in the section.

Each workflow section has one numbered list of steps and one example request body per operation in a `json` block.
`get_review_queue` and `put_agent_grade` arrive in S13C. Until then the guide names them in "Continue later" with the note "(available after the rubric step)", and does not list them in "Operations used". S13C adds them to that list.

### 3.4 Contract test

`tests/contract/test_agent_guide.py::test_each_named_operation_exists` reads the "Operations used" section, builds the app with `create_app` in test mode off, reads the OpenAPI description, and fails for each name without the path `/api/v1/<name>`.
`tests/contract/test_agent_guide.py::test_each_backticked_operation_in_body_is_listed` fails when a backticked name of the form `[a-z]+(_[a-z]+)+` in sections 2 to 6 is an operation of the registry and is not in "Operations used".

### 3.5 Must not change

The operations and shapes of S09A, S10A, S10B (this step calls them), the session builder (S07B), `tools/verify/`, `tests/fixtures/corpus/`, the existing installation.

## 4. Frameworks and libraries

fastapi 0.165.1, pydantic 2.14.4, pytest 9.2.0. No new package.

## 5. Files to create or change

```text
AGENT_GUIDE.md
organon/records/__init__.py  subject_record.py  learner_record.py  since.py  cursor.py
organon/ops/records.py
tests/unit/records/test_cursor.py
tests/integration/test_records_api.py
tests/contract/test_agent_guide.py
```

## 6. Tests to write first

| Test | Proves |
|---|---|
| `test_cursor.py::test_round_trip` | `decode(encode(a, b)) == (a, b)` |
| `test_records_api.py::test_subject_record_counts_units_per_source` | A fixture with 1 source and 5 units gives `count` 5 and one `by_source` entry |
| `test_records_api.py::test_learner_record_has_each_part` | Each key of §3.2 is present with its type |
| `test_records_api.py::test_learner_record_pages_inputs` | 5 inputs with `limit` 2 give 3 pages and every input once |
| `test_records_api.py::test_records_since_excludes_older_rows` | Inputs at 08:00 and 10:00, `since` 09:00, give only the second |
| `test_records_api.py::test_since_without_offset_is_rejected` | `since` `2026-12-01T09:00:00` gives 422 with `field` `since` |
| `test_records_api.py::test_retired_item_appears_in_item_changes` | `retire_item` after `since` gives one `item_changes` entry with `status` `retired` |
| `test_agent_guide.py::test_each_named_operation_exists` | §3.4 |
| `test_agent_guide.py::test_each_backticked_operation_in_body_is_listed` | §3.4 |

## 7. VALs

Setup: [protocol §3](../verification-protocol.md#3-setup-from-a-clean-clone) with `STEP=S12A`, then `serve.sh start`.
Save SEED_SUBJECT, SEED_CORPUS, SEED_PATH and SEED_ITEMS of [protocol §7.3](../verification-protocol.md#73-seeds) and run them in order with `--vars $EVIDENCE/vars.json`.

Save this script as `$WORK/two_weeks.py`. On 2026-12-07 and on 2026-12-14 it answers each item of the session once; the `choice@1` item (`item3` of SEED_ITEMS) and the `typed-answer@1` item (`item4`) get wrong answers, the flashcards get the rating 3. It prints the time between the two days, for the `since` VAL.

```python
import json, os, sys, urllib.request

BASE = f"http://127.0.0.1:{os.environ['ORGANON_PORT']}/api/v1/"
WRONG = {"choice@1": {"selected": [0]}, "typed-answer@1": {"text": "Castilla"}, "flashcard@1": {"rating": 3}}

def call(op, body):
    req = urllib.request.Request(BASE + op, json.dumps(body).encode(), {"content-type": "application/json"})
    with urllib.request.urlopen(req) as r:
        return json.load(r)

v = json.load(open(sys.argv[1]))
for day in ("2026-12-07", "2026-12-14"):
    now = f"{day}T08:00:00-03:00"
    call("_test/clock", {"now": now})
    call("_test/prebuild", {"subject_id": v["subject"], "path_id": v["path"]})
    t = call("get_today", {"subject_id": v["subject"], "device": "computer"})
    item, seen = t["items"][0], set()
    while item is not None and item["item_id"] not in seen:
        seen.add(item["item_id"])
        out = call("submit_input", {"subject_id": v["subject"], "session_id": t["session_id"], "item_id": item["item_id"],
                                    "context": "test" if item["type"] != "flashcard@1" else "review",
                                    "content": WRONG[item["type"]], "confidence": "sure" if item["type"] != "flashcard@1" else None,
                                    "started_at": now, "seconds": 12})
        item = out["next_item"]
print("ok")
```

```gherkin
Scenario: VAL_DEV_S12A_1 The agent reads the record of the subject
  # covers: SYS_STUDY_SubjectRecordApi
  Given the seeded subject with one source and one path
  When the agent calls get_subject_record
  Then the record has the source with its origin and hash, the unit counts and the path with its goal
```

```bash
run_val.sh VAL_DEV_S12A_1 -- "S=\$(jq -r .subject $EVIDENCE/vars.json); curl -sf -X POST -H 'content-type: application/json' -d \"{\\\"subject_id\\\": \\\"\$S\\\"}\" http://127.0.0.1:$ORGANON_PORT/api/v1/get_subject_record | tee $EVIDENCE/subject_record.json | jq -e '(.sources | length == 1) and (.sources[0].origin_path | endswith(\"es-quijote.md\")) and (.sources[0].sha256 | length == 64) and (.units.leaf_count >= 3) and (.units.by_source | length == 1) and (.paths[0].goal == \"travel\") and (.paths[0].unit_ids | length == 2)'"
```

Pass condition: exit 0.

```gherkin
Scenario: VAL_DEV_S12A_2 The agent reads two weeks of the learner record
  # covers: SYS_STUDY_LearnerRecordApi
  Given inputs of the learner on 2026-12-07 and on 2026-12-14
  When the agent calls get_learner_record
  Then the record has the goal, the inputs with their grades, the progress values, the review states and the study time
```

```bash
run_val.sh VAL_DEV_S12A_2.1 -- "python $WORK/two_weeks.py $EVIDENCE/vars.json | grep -qx ok"
run_val.sh VAL_DEV_S12A_2.2 -- "S=\$(jq -r .subject $EVIDENCE/vars.json); P=\$(jq -r .path $EVIDENCE/vars.json); curl -sf -X POST -H 'content-type: application/json' -d \"{\\\"subject_id\\\": \\\"\$S\\\", \\\"path_id\\\": \\\"\$P\\\"}\" http://127.0.0.1:$ORGANON_PORT/api/v1/get_learner_record | tee $EVIDENCE/learner_record.json | jq -e '(.path.goal == \"travel\") and (.inputs | length >= 8) and (.inputs | all(.grades | length >= 1)) and ([.inputs[].at[0:10]] | unique == [\"2026-12-07\", \"2026-12-14\"]) and (.progress.parts | length >= 1) and (.review_states | length >= 5) and (.review_states | all(.retrievability >= 0 and .retrievability <= 1)) and (.study_time.days | length == 28) and (.weak_points[0].wrong >= 2)'"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S12A_3 The agent reads only the records after a given time
  # covers: SYS_STUDY_RecordsSince
  Given the inputs of VAL_DEV_S12A_2
  When the agent calls get_records_since with 2026-12-10T00:00:00-03:00
  Then each input in the result is from 2026-12-14, and there is at least one
```

```bash
run_val.sh VAL_DEV_S12A_3 -- "S=\$(jq -r .subject $EVIDENCE/vars.json); P=\$(jq -r .path $EVIDENCE/vars.json); curl -sf -X POST -H 'content-type: application/json' -d \"{\\\"subject_id\\\": \\\"\$S\\\", \\\"path_id\\\": \\\"\$P\\\", \\\"since\\\": \\\"2026-12-10T00:00:00-03:00\\\"}\" http://127.0.0.1:$ORGANON_PORT/api/v1/get_records_since | jq -e '(.inputs | length >= 4) and (.inputs | all(.at | startswith(\"2026-12-14\"))) and (.path_changes | length == 0) and has(\"flags\") and has(\"item_changes\")'"
```

Pass condition: exit 0.

```gherkin
Scenario: VAL_DEV_S12A_4 Items that the agent adds on weak points are in the next prepared session
  # covers: SYS_STUDY_LearnerRecordApi, SYS_STUDY_ApiOperations
  Given the weak points of the learner after two weeks
  When the agent adds a new choice item on the unit of the weakest item
  And the session of the next day is prepared
  Then the new item is in that session on the computer
```

```bash
cat > "$WORK/weak_items.json" <<'JSON'
{"steps": [
  {"op": "get_weak_points", "body": {"subject_id": "${subject}", "path_id": "${path}"}, "expect": ".items[0].wrong >= 2", "save": {"weak": ".items[0].item_id"}},
  {"op": "add_items", "body": {"subject_id": "${subject}", "path_id": "${path}", "items": [
    {"type": "choice@1", "unit_id": "${leaf1}", "body": {"prompt": "¿Dónde vivía el hidalgo?", "options": ["En Castilla", "En la Mancha", "En Aragón"]}, "answer": {"correct": [1]},
     "citations": [{"passage_id": "${p1}", "quote": "En un lugar de la Mancha"}]}]}, "save": {"new_item": ".item_ids[0]"}},
  {"op": "_test/clock", "body": {"now": "2026-12-15T08:00:00-03:00"}},
  {"op": "_test/prebuild", "body": {"subject_id": "${subject}", "path_id": "${path}"}},
  {"op": "get_today", "body": {"subject_id": "${subject}", "device": "computer"}, "expect": "[.items[].item_id] | index(\"${new_item}\") != null"}
]}
JSON
run_val.sh VAL_DEV_S12A_4.1 -- "apiseq.py $WORK/weak_items.json --vars $EVIDENCE/vars.json"
run_val.sh VAL_DEV_S12A_4.2 -- "browse.py --val VAL_DEV_S12A_4 --do goto:/#/today --do expect-visible:[data-section=today] --do check:fits-width --do check:touch-targets --do check:axe --do check:no-external --do check:console-clean --do shot:today-with-agent-item"
```

Pass condition: each command exits 0. Command 1 proves that the new item is in the next prepared session. Command 2 opens that session on the four profiles and keeps a screenshot of each.

```gherkin
Scenario: VAL_DEV_S12A_5 The agent guide names only operations that exist
  # covers: SYS_STUDY_AgentGuide, SYS_STUDY_ApiOperations
  Given AGENT_GUIDE.md at the repository root
  When the verifier compares the "Operations used" section with the OpenAPI description
  Then each named operation has its route, and the guide has the eight sections
```

```bash
run_val.sh VAL_DEV_S12A_5.1 -- "for h in '## Find the server' '## Collect a corpus' '## Design a path' '## Write material' '## Continue later' '## Add a tool' '## Rules' '## Operations used'; do grep -qx \"\$h\" AGENT_GUIDE.md || { echo \"missing \$h\"; exit 1; }; done"
run_val.sh VAL_DEV_S12A_5.2 -- "curl -sf http://127.0.0.1:$ORGANON_PORT/api/v1/openapi.json > $EVIDENCE/openapi.json && sed -n '/^## Operations used\$/,/^## /p' AGENT_GUIDE.md | grep -oE '^- \`[a-z_]+\`\$' | tr -d '\`- ' | sort -u > $EVIDENCE/guide_ops.txt && test \$(wc -l < $EVIDENCE/guide_ops.txt) -ge 25 && while read op; do jq -e --arg p \"/api/v1/\$op\" '.paths[\$p].post != null' $EVIDENCE/openapi.json > /dev/null || { echo \"no route for \$op\"; exit 1; }; done < $EVIDENCE/guide_ops.txt"
run_val.sh VAL_DEV_S12A_5.3 -- "python -m pytest -q tests/contract/test_agent_guide.py"
```

Pass condition: each command exits 0. `guide_ops.txt` holds at least 25 operations, the count of the workflows of §3.3 without the two operations of S13C.

```gherkin
Scenario: VAL_DEV_S12A_6 All tests pass
  # covers: SYS_STUDY_SubjectRecordApi, SYS_STUDY_RecordsSince
  When the verifier runs pytest on the new and the old tests
  Then no test fails
```

```bash
run_val.sh VAL_DEV_S12A_6 -- "python -m pytest -q tests testes"
```

Pass condition: exit 0.

After the last VAL: `serve.sh stop`.

## 8. Out of scope

- `get_review_queue` and `put_agent_grade` (S13C).
- A web view of the records; the learner sees the same values in Progress and History.
- Any language model call: the agent is outside the platform ([decision 0010](../../decisions/0010-optional-later-agent-grade.md)).
