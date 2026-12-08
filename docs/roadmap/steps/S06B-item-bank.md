# S06B: Item bank: add items with citations, versions, narration text, source link

Wave 6. Model class: low-budget implementer (validation against the catalog and the citation check). Size: M. Slice: 6.

## 1. Goal

Let the agent add learning items to a path through the API. Each item has an enabled item type, a leaf unit of the path, a body and an answer that are valid against the schemas of the type, and citations whose quotes match their passages.
The platform rejects an item with a wrong quote, keeps each item linked to its unit and its source position, keeps old item versions, keeps the items of the units that stay in a new path version, and stores narration texts.

- System requirements delivered: `SYS_STUDY_ItemSourceLink`, `SYS_STUDY_ItemCitationCheck`, `SYS_STUDY_AgentItems` (link to the unit; S07B puts the items in the next session), `SYS_STUDY_PathUpdate` (items of units that stay keep their ids, inputs and schedules), `SYS_STUDY_NarrationText` (storage; S08B makes the speech).
- Acceptance scenarios moved forward: `VAL_STUDY_ItemTracesToSource`, `VAL_STUDY_SetUpPathWithAgent`.

## 2. Depends on

| Step | What it gives |
|---|---|
| S06A | Paths, versions, `path_unit`, the hook `organon.paths.hooks.after_new_version` |
| S05B | `organon.corpus.citations.verify(conn, passage_id, quote) -> CitationMatch(match: bool, position: int or None, similarity: float)` and the `citation` table (`id`, `owner_kind`, `owner_id`, `passage_id`, `quote`, `match_position`) |
| S02E | The core item types `flashcard@1`, `choice@1`, `typed-answer@1` with their body, answer and input schemas |
| S02D | `organon.plugins.catalog.item_types_for_path(conn, path_id) -> list[ItemTypeInfo]` (the data of `get_item_types`) |
| S03B | `unit`, `passage`, `source`, `get_unit` |

## 3. Architecture slice

Components: `CMP_ItemBank`, `CMP_CorpusService` (citation check, used only).
Read first: [agent-api.md §2.4](../../architecture/agent-api.md), [data-model.md §2.2](../../architecture/data-model.md), [corpus-pipeline.md §6](../../architecture/corpus-pipeline.md), README [§8.1](../README.md#81-interface-ledger).

### 3.1 Operations

| Operation | Who | Writes | Input | Output |
|---|---|---|---|---|
| `add_items` | A | yes | `{"subject_id", "path_id", "items": [{"type": "<id>@<major>", "unit_id", "body": {}, "answer": {}, "rubric"?: {}, "media"?: [], "citations": [{"passage_id", "quote"}] (1 to 20)}]` (1 to 200 items) | `{"item_ids": [str]}` in the input order |
| `list_items` | A, W | no | `{"subject_id", "path_id", "status"?: "active" or "retired", "unit_id"?, "limit"?, "cursor"?}` | `{"items": [{"item_id", "type", "unit_id", "status", "version", "origin", "created_at"}], "next_cursor"}` |
| `get_item` | A, W | no | `{"subject_id", "item_id"}` | `{"item_id", "path_id", "type", "unit_id", "status", "version", "origin", "body", "answer", "rubric", "media", "citations": [{"passage_id", "quote", "match_position"}]}` |
| `update_item` | A | yes | `{"subject_id", "item_id", "body"?, "answer"?, "rubric"?, "media"?, "citations"?, "reason"}` | `{"item_id", "version"}`; the same checks as `add_items` |
| `retire_item` | A | yes | `{"subject_id", "item_id", "reason"}` | `{"item_id", "status": "retired"}` |
| `put_narration` | A | yes | `{"subject_id", "item_id"?, "unit_id"?, "text"}` (exactly one of `item_id` and `unit_id`; text 1 to 20,000 chars) | `{"narration_id", "job_id": null}`. S08B fills `job_id` |
| `get_item_source` | A, W | no | `{"subject_id", "item_id"}` | `{"item_id", "unit": <get_unit output with format text>, "citations": [{"passage_id", "quote", "match_position"}]}` |

Checks of `add_items` and `update_item`, per item `i` and citation `j`. The request is atomic: when one check fails, no item is stored, and the response lists every failure.

| Check | Code | Status | `field` |
|---|---|---|---|
| The type is enabled for the path | `item_type_not_enabled` | 422 | `items[i].type` |
| The unit exists | `unknown_unit` | 404 | `items[i].unit_id` |
| The unit is a leaf unit | `not_leaf_unit` | 422 | `items[i].unit_id` |
| The unit is in the current version of the path | `unit_not_in_path` | 422 | `items[i].unit_id` |
| `body`, `answer`, `rubric` are valid against the schemas of the type | `schema_violation` | 422 | `items[i].body.<path of the schema error>` |
| The passage exists and is in the unit of the item or in another unit of the same source | `unknown_passage` | 422 | `items[i].citations[j].passage_id` |
| The quote matches the passage (`verify(...).match`) | `citation_mismatch` | 422 | `items[i].citations[j].quote`; the `message` gives the best position and the similarity |

When the failures have more than one status, the response status is 422.

Rules:

1. A new item gets the id `i-` plus 12 hex characters, `origin = "agent"`, `version = 1`, `status = "active"`, `created_at = clock.now()`.
2. The item stores its unit (`unit_id`) and its source position: the citations with `match_position` (`SYS_STUDY_ItemSourceLink`).
3. `update_item` copies the current body, answer, rubric, media and citations into `item_version`, then writes the new values and `version + 1`. The item id, its inputs and its schedule stay.
4. `retire_item` sets `status = retired`. Its records stay.
5. The hook `after_new_version(conn, path_id, version, unit_ids)` now: sets `status = retired` with the reason `unit_left_path` on each active item whose unit is not in `unit_ids`, and sets `status = active` on each item retired with the reason `unit_left_path` whose unit is again in `unit_ids`. Item ids do not change, so inputs and schedules stay with them (`SYS_STUDY_PathUpdate`).
6. Narration: one `narration` row per item or unit; a new text for the same item replaces `text` and clears `speech_key`.

### 3.2 Tables (migration `0610_items.sql`)

| Table | Columns |
|---|---|
| `item` | as [data-model.md §2.2](../../architecture/data-model.md), plus `retired_reason TEXT`; `CHECK (origin IN ('agent','learner','imported'))`, `CHECK (status IN ('active','retired'))` |
| `item_version` | `item_id`, `version`, `body_json`, `answer_json`, `rubric_json`, `media_json`, `citations_json`, `reason`, `replaced_at`; primary key (`item_id`, `version`) |
| `narration` | `id`, `item_id`, `unit_id`, `text`, `speech_key`; `CHECK ((item_id IS NULL) <> (unit_id IS NULL))` |

Citations of items use the `citation` table of S05B with `owner_kind = 'item'`.

### 3.3 Must not change

`pscpp/`, `painel/`, `scripts/`, `testes/`, `tools/verify/`, `tests/fixtures/corpus/`, the citation rules of S05B, the path document and the path operations of S06A (only the hook body changes), the plugin catalog of S02D.

## 4. Frameworks and libraries

jsonschema 4.26.0, pydantic 2.14.4, fastapi 0.165.1. No new package.

## 5. Files to create or change

```text
organon/items/__init__.py
organon/items/validate.py       validate_items(conn, path_id, items) -> list[FieldError]
organon/items/bank.py           add_items, list_items, get_item, update_item, retire_item, put_narration, item_source
organon/paths/hooks.py          after_new_version retires and restores items
organon/ops/items.py            the seven operations
organon/store/migrations/0610_items.sql
tests/unit/items/test_validate.py
tests/integration/test_items_api.py
tests/integration/test_path_update_keeps_items.py
```

## 6. Tests to write first

| Test | Proves |
|---|---|
| `test_validate.py::test_wrong_quote_gives_citation_mismatch_with_field` | The quote `QBAD` (protocol §7.2) gives `items[0].citations[0].quote` and the code `citation_mismatch` |
| `test_validate.py::test_type_not_enabled` | `code-exercise@1` on a path where it is not enabled gives `item_type_not_enabled` |
| `test_validate.py::test_body_schema_violation_field` | A `choice@1` body without `options` gives `items[0].body` with `schema_violation` |
| `test_validate.py::test_all_failures_listed` | Two bad items give two errors, and no item is stored |
| `test_items_api.py::test_add_and_get_item_with_source_link` | `get_item_source` returns the unit text that contains the quote and the source origin |
| `test_items_api.py::test_update_keeps_id_and_old_version` | After `update_item`, `version` is 2 and `item_version` has version 1 |
| `test_items_api.py::test_narration_stored_with_item_and_unit` | `put_narration` for an item stores the text; the narration joins to the unit of the item |
| `test_path_update_keeps_items.py::test_unit_leaves_and_returns` | Version 2 without leaf2 retires its item; version 3 with leaf2 makes the same item id active again |

## 7. VALs

Setup: [protocol §3](../verification-protocol.md#3-setup-from-a-clean-clone) with `STEP=S06B`, then:

```bash
cat > "$WORK/SEED_ITEMS.json" <<'JSON'
{"steps": [
  {"op": "add_items", "body": {"subject_id": "${subject}", "path_id": "${path}", "items": [
    {"type": "flashcard@1", "unit_id": "${leaf1}", "body": {"front": "¿Dónde vivía el hidalgo?"}, "answer": {"back": "En un lugar de la Mancha"}, "citations": [{"passage_id": "${p1}", "quote": "En un lugar de la Mancha"}]},
    {"type": "flashcard@1", "unit_id": "${leaf1}", "body": {"front": "¿Qué no quiere recordar el narrador?"}, "answer": {"back": "El nombre del lugar"}, "citations": [{"passage_id": "${p1}", "quote": "de cuyo nombre no quiero acordarme"}]},
    {"type": "choice@1", "unit_id": "${leaf1}", "body": {"prompt": "¿Cuándo vivía el hidalgo?", "options": ["Hace mucho tiempo", "No hace mucho tiempo", "En el futuro"]}, "answer": {"correct": [1]}, "citations": [{"passage_id": "${p1}", "quote": "no ha mucho tiempo que vivía un hidalgo"}]},
    {"type": "typed-answer@1", "unit_id": "${leaf1}", "body": {"prompt": "Complete: En un lugar de la ..."}, "answer": {"accepted": ["Mancha"]}, "citations": [{"passage_id": "${p1}", "quote": "En un lugar de la Mancha"}]},
    {"type": "flashcard@1", "unit_id": "${leaf2}", "body": {"front": "Primeras palabras del capítulo 2"}, "answer": {"back": "${q2}"}, "citations": [{"passage_id": "${p2}", "quote": "${q2}"}]}
  ]}, "save": {"item1": ".item_ids[0]", "item3": ".item_ids[2]", "item4": ".item_ids[3]"}}
]}
JSON
serve.sh start
api() { curl -s -X POST -H 'content-type: application/json' -d "$2" "http://127.0.0.1:$ORGANON_PORT/api/v1/$1"; }
apis() { curl -s -o "$EVIDENCE/last.json" -w '%{http_code}' -X POST -H 'content-type: application/json' -d "$2" "http://127.0.0.1:$ORGANON_PORT/api/v1/$1"; }
export -f api apis
cat > "$WORK/SEED_SUBJECT.json" <<'JSON'
{"steps": [
  {"op": "create_subject", "body": {"title": "Spanish", "language": "es"}, "save": {"subject": ".subject_id"}}
]}
JSON
cat > "$WORK/SEED_CORPUS.json" <<'JSON'
{"steps": [
  {"op": "add_source", "body": {"subject_id": "${subject}", "file_path": "${PWD}/tests/fixtures/corpus/es-quijote.md", "type": "text", "language": "es", "title": "Don Quijote, capítulos 1 a 3"}, "save": {"source": ".source_id", "job": ".job_id"}},
  {"op": "get_job", "body": {"job_id": "${job}"}, "until": ".state == \"done\"", "timeout_s": 300},
  {"op": "get_outline", "body": {"subject_id": "${subject}", "source_id": "${source}"}, "expect": "[.. | objects | select(.is_leaf == true)] | length >= 3",
   "save": {"leaf1": "[.. | objects | select(.is_leaf == true)][0].unit_id", "leaf2": "[.. | objects | select(.is_leaf == true)][1].unit_id"}},
  {"op": "get_unit", "body": {"subject_id": "${subject}", "unit_id": "${leaf1}", "format": "passages"}, "save": {"p1": ".passages[0].passage_id"}},
  {"op": "get_unit", "body": {"subject_id": "${subject}", "unit_id": "${leaf2}", "format": "passages"}, "save": {"p2": ".passages[0].passage_id", "q2": ".passages[0].text[0:30]"}}
]}
JSON
cat > "$WORK/SEED_PATH.json" <<'JSON'
{"steps": [
  {"op": "put_path", "body": {"subject_id": "${subject}", "document": {
    "schema_version": 1, "id": "spanish-travel", "title": "Spanish", "goal": "travel",
    "time_target": {"valid_from": "2026-12-01", "minutes": {"mon": 30, "tue": 30, "wed": 30, "thu": 30, "fri": 30, "sat": 30, "sun": 30}},
    "units": ["${leaf1}", "${leaf2}"]}}, "save": {"path": ".path_id"}},
  {"op": "set_active_path", "body": {"subject_id": "${subject}", "path_id": "${path}"}}
]}
JSON
for s in SEED_SUBJECT SEED_CORPUS SEED_PATH; do apiseq.py "$WORK/$s.json" --vars "$EVIDENCE/vars.json"; done
S=$(jq -r .subject "$EVIDENCE/vars.json"); P=$(jq -r .path "$EVIDENCE/vars.json")
L1=$(jq -r .leaf1 "$EVIDENCE/vars.json"); L2=$(jq -r .leaf2 "$EVIDENCE/vars.json"); P1=$(jq -r .p1 "$EVIDENCE/vars.json")
```

```gherkin
Scenario: VAL_DEV_S06B_1 The agent adds items with exact quotes
  # covers: SYS_STUDY_AgentItems, SYS_STUDY_ItemSourceLink
  Given the path of SEED_PATH
  When the verifier runs SEED_ITEMS
  Then the path has 5 active items, each linked to its unit, and the first item has a citation with a match position
```

```bash
run_val.sh VAL_DEV_S06B_1.1 -- "apiseq.py $WORK/SEED_ITEMS.json --vars $EVIDENCE/vars.json"
I1=$(jq -r .item1 "$EVIDENCE/vars.json")
run_val.sh VAL_DEV_S06B_1.2 -- "api list_items '{\"subject_id\": \"$S\", \"path_id\": \"$P\", \"status\": \"active\"}' | jq -e '(.items | length) == 5 and ([.items[] | select(.unit_id == \"$L1\")] | length) == 4 and ([.items[] | select(.unit_id == \"$L2\")] | length) == 1 and (.items | all(.origin == \"agent\"))'"
run_val.sh VAL_DEV_S06B_1.3 -- "api get_item '{\"subject_id\": \"$S\", \"item_id\": \"$I1\"}' | jq -e '.unit_id == \"$L1\" and .citations[0].passage_id == \"$P1\" and .citations[0].quote == \"En un lugar de la Mancha\" and (.citations[0].match_position | type) == \"number\"'"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S06B_2 An item with a wrong quote is rejected with a typed error
  # covers: SYS_STUDY_ItemCitationCheck
  Given the path of SEED_PATH
  When the agent adds two items, the second with the quote QBAD
  Then the status is 422, the error is citation_mismatch on items[1].citations[0].quote
  And no item of the request is stored
```

```bash
BODY="{\"subject_id\": \"$S\", \"path_id\": \"$P\", \"items\": [{\"type\": \"flashcard@1\", \"unit_id\": \"$L1\", \"body\": {\"front\": \"A\"}, \"answer\": {\"back\": \"B\"}, \"citations\": [{\"passage_id\": \"$P1\", \"quote\": \"de cuyo nombre no quiero acordarme\"}]}, {\"type\": \"flashcard@1\", \"unit_id\": \"$L1\", \"body\": {\"front\": \"C\"}, \"answer\": {\"back\": \"D\"}, \"citations\": [{\"passage_id\": \"$P1\", \"quote\": \"En un lugar de la Castilla\"}]}]}"
run_val.sh VAL_DEV_S06B_2.1 -- "test \$(apis add_items '$BODY') = 422 && jq -e '[.errors[] | {field, code}] == [{\"field\": \"items[1].citations[0].quote\", \"code\": \"citation_mismatch\"}] and (.errors[0].message | length) > 0' $EVIDENCE/last.json"
run_val.sh VAL_DEV_S06B_2.2 -- "api list_items '{\"subject_id\": \"$S\", \"path_id\": \"$P\"}' | jq -e '.items | length == 5'"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S06B_3 Items that break the catalog are rejected
  # covers: SYS_STUDY_ItemCitationCheck, SYS_STUDY_AgentItems
  Given the path of SEED_PATH
  When the agent adds an item of a type that is not enabled, an item with a bad body and an item on a parent unit
  Then each failure has its field and its code
```

```bash
PARENT=$(api get_outline "{\"subject_id\": \"$S\"}" | jq -r '[.. | objects | select(.is_leaf == false)][0].unit_id')
BODY3="{\"subject_id\": \"$S\", \"path_id\": \"$P\", \"items\": [{\"type\": \"code-exercise@1\", \"unit_id\": \"$L1\", \"body\": {}, \"answer\": {}, \"citations\": [{\"passage_id\": \"$P1\", \"quote\": \"En un lugar de la Mancha\"}]}, {\"type\": \"choice@1\", \"unit_id\": \"$L1\", \"body\": {\"prompt\": \"x\"}, \"answer\": {\"correct\": [0]}, \"citations\": [{\"passage_id\": \"$P1\", \"quote\": \"En un lugar de la Mancha\"}]}, {\"type\": \"flashcard@1\", \"unit_id\": \"$PARENT\", \"body\": {\"front\": \"x\"}, \"answer\": {\"back\": \"y\"}, \"citations\": [{\"passage_id\": \"$P1\", \"quote\": \"En un lugar de la Mancha\"}]}]}"
run_val.sh VAL_DEV_S06B_3 -- "test \$(apis add_items '$BODY3') = 422 && jq -e '([.errors[] | select(.field == \"items[0].type\") | .code] == [\"item_type_not_enabled\"]) and ([.errors[] | select(.field | startswith(\"items[1].body\")) | .code] | index(\"schema_violation\") != null) and ([.errors[] | select(.field == \"items[2].unit_id\") | .code] == [\"not_leaf_unit\"])' $EVIDENCE/last.json"
```

Pass condition: exit 0.

```gherkin
Scenario: VAL_DEV_S06B_4 The source link gives the unit text and the origin of its source
  # covers: SYS_STUDY_ItemSourceLink
  Given the items of SEED_ITEMS
  When the web interface asks for the source of the first item
  Then the unit text contains the quote Q1 and the source origin has the file path and the hash of the fixture
```

```bash
SHA=$(sha256sum tests/fixtures/corpus/es-quijote.md | cut -d' ' -f1)
run_val.sh VAL_DEV_S06B_4 -- "api get_item_source '{\"subject_id\": \"$S\", \"item_id\": \"$I1\"}' | jq -e '.unit.unit_id == \"$L1\" and (.unit.text | contains(\"En un lugar de la Mancha\")) and .unit.source.sha256 == \"$SHA\" and (.unit.source.origin_path | endswith(\"es-quijote.md\")) and (.unit.source.entered_at | length) > 0 and .citations[0].quote == \"En un lugar de la Mancha\"'"
```

Pass condition: exit 0.

```gherkin
Scenario: VAL_DEV_S06B_5 A new path version keeps the items of the units that stay
  # covers: SYS_STUDY_PathUpdate
  Given the 5 items of SEED_ITEMS on leaf1 and leaf2
  When the agent puts version 2 of the path with leaf1 only
  Then the 4 items of leaf1 stay active with the same ids and the item of leaf2 is retired
  When the agent puts version 3 with leaf1 and leaf2
  Then the same item of leaf2 is active again with its id
```

```bash
DOC=$(api get_path "{\"subject_id\": \"$S\", \"path_id\": \"$P\", \"version\": 1}" | jq -c '{schema_version: 1, id: .path_id, title, goal, time_target, units: [.units[].unit_id]}')
IDS1=$(api list_items "{\"subject_id\": \"$S\", \"path_id\": \"$P\"}" | jq -c '[.items[] | select(.unit_id == "'"$L1"'") | .item_id] | sort')
I5=$(api list_items "{\"subject_id\": \"$S\", \"path_id\": \"$P\"}" | jq -r '[.items[] | select(.unit_id == "'"$L2"'")][0].item_id')
run_val.sh VAL_DEV_S06B_5.1 -- "api put_path '{\"subject_id\": \"$S\", \"document\": $(jq -c '.units = [.units[0]]' <<< "$DOC")}' | jq -e '.version == 2'"
run_val.sh VAL_DEV_S06B_5.2 -- "api list_items '{\"subject_id\": \"$S\", \"path_id\": \"$P\", \"status\": \"active\"}' | jq -e '([.items[].item_id] | sort) == $IDS1'"
run_val.sh VAL_DEV_S06B_5.3 -- "api get_item '{\"subject_id\": \"$S\", \"item_id\": \"$I5\"}' | jq -e '.status == \"retired\"'"
run_val.sh VAL_DEV_S06B_5.4 -- "api put_path '{\"subject_id\": \"$S\", \"document\": $DOC}' | jq -e '.version == 3' && api get_item '{\"subject_id\": \"$S\", \"item_id\": \"$I5\"}' | jq -e '.status == \"active\"'"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S06B_6 Item versions and narration texts are stored
  # covers: SYS_STUDY_NarrationText, SYS_STUDY_PathUpdate
  Given the first item of SEED_ITEMS
  When the agent updates its answer with a reason
  Then the item keeps its id with version 2
  When the agent puts a narration text for the item
  Then the narration is stored with the item and the unit of the item
```

```bash
run_val.sh VAL_DEV_S06B_6.1 -- "api update_item '{\"subject_id\": \"$S\", \"item_id\": \"$I1\", \"answer\": {\"back\": \"En un lugar de la Mancha, España\"}, \"reason\": \"more context\"}' | jq -e '.item_id == \"$I1\" and .version == 2'"
run_val.sh VAL_DEV_S06B_6.2 -- "api put_narration '{\"subject_id\": \"$S\", \"item_id\": \"$I1\", \"text\": \"En un lugar de la Mancha vivía un hidalgo.\"}' | tee $EVIDENCE/narration.json | jq -e '(.narration_id | length) > 0'"
run_val.sh VAL_DEV_S06B_6.3 -- "python -c \"import sqlite3,sys; c=sqlite3.connect(sys.argv[1]); r=c.execute('select n.text, i.unit_id from narration n join item i on i.id = n.item_id where n.item_id = ?', (sys.argv[2],)).fetchone(); assert r == ('En un lugar de la Mancha vivía un hidalgo.', sys.argv[3]), r\" $ORGANON_HOME/subjects/$S/subject.sqlite $I1 $L1"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S06B_7 The unit and integration tests pass
  # covers: SYS_STUDY_ItemCitationCheck
  When the verifier runs pytest
  Then no test fails
```

```bash
run_val.sh VAL_DEV_S06B_7 -- "python -m pytest -q tests testes"
```

Pass condition: exit 0.

After the last VAL: `serve.sh stop`.

## 8. Out of scope

- Items in prepared sessions (S07B), flags (S09A), speech jobs for narration (S08B).
- The source link view in the browser (S06C).
- Template variants and item media rendering (S14C).
