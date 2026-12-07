# S03B: Ingest pipeline, structure, passages, edits, report, outline and unit read

Wave 4. Model class: strong model (stable ids and the replay of edits are subtle). Size: L. Slice: 3.

## 1. Goal

Turn a raw source into a tree of units with passages and exact locators, through an ingestor plugin that runs in a plugin worker.
Give the agent the outline, the full text of a unit, single passages with their neighbors, structure edits that survive a new detection, and an ingestion report.
This step also delivers the first built-in ingestor, `text`, for Markdown and plain text. The ingestors for PDF (S03C), PPTX, EPUB and HTML (S03D), media (S04A) and Docling (S15A) plug into this pipeline with no change to it.

- System requirements delivered: `SYS_STUDY_TextExtraction` (text sources), `SYS_STUDY_UnitSplit`, `SYS_STUDY_SourceFormats` (the pipeline side of the ingestor contract), `SYS_STUDY_IngestReport`, `SYS_STUDY_StructureEdit`, `SYS_STUDY_CorpusOutline`, `SYS_STUDY_UnitRead`.
- Acceptance scenarios moved forward: `VAL_STUDY_SetUpPathWithAgent` (structure step), `VAL_STUDY_ItemTracesToSource` (units and passages that items cite).

## 2. Depends on

| Step | What it gives |
|---|---|
| S03A | `add_source`, `list_sources`, the tables `source` and `ingest_run`, the raw file at `files/raw/<sha256>.<ext>`, the job kind `add_source` whose handler calls `organon/corpus/ingest_entry.py::ingest_source(conn, source_id, ingestor)` after the file is stored, and the route `GET /media/<subject_id>/<path under files/>` |
| S02D | The plugin host: the built-in plugin folders `plugins/builtin/<id>/` registered at start with the state `confirmed`, and the worker client that sends one request of the worker protocol and returns the reply |
| S02A | The ingestor contract `ingestor@1` and its output schema `plugin-kit/contracts/ingestor-output.schema.json` (the JSON lines of the [README ledger](../README.md#81-interface-ledger)) |
| S01A | Operation registry, store, migrations, job runner, clock |

## 3. Architecture slice

Components: `CMP_IngestPipeline`, `CMP_CorpusService`, `CMP_BuiltinIngestors` (the `text` ingestor).
Read first: [corpus-pipeline.md §1, §3, §4, §6](../../architecture/corpus-pipeline.md), [data-model.md §2.1](../../architecture/data-model.md), [plugin-architecture.md §4.5](../../architecture/plugin-architecture.md), the [README ledger](../README.md#81-interface-ledger) (rows `get_outline`, `get_unit`, Locator, Ingestor output, Worker protocol).

### 3.1 Pipeline

```mermaid
flowchart TB
    job[Job add_source or ingest: source id, optional ingestor id] --> pick[Pick the ingestor]
    pick --> worker[Worker request ingest: raw path, source, params, out path]
    worker --> lines[Read the JSON lines; validate each line against the output schema]
    lines --> tree[Build the unit tree]
    tree --> fallback{Units from the ingestor?}
    fallback -->|no| ranges[Fixed ranges: origin page_range, warning structure_fallback_range]
    fallback -->|yes| size[Size rules: split large leaves, merge small leaves]
    ranges --> size
    size --> ids[Stable unit ids and passage ids]
    ids --> edits[Replay the stored edits in order]
    edits --> write[Write units, passages, figures, ingest_run report in one transaction]
    write --> hooks[After-ingest hooks: S05A adds indexing here]
```

### 3.2 Modules and their public interfaces

| Module | Public interface |
|---|---|
| `organon/corpus/ingestor_choice.py` | `choose_ingestor(source: SourceRow, forced: str or None, plugins: list[PluginInfo], params: CorpusParams) -> str`. Order: the forced id; then the subject parameter `corpus.default_ingestor.<ext>` when that plugin is installed and confirmed; then the first confirmed ingestor whose `kind_fields.file_types` holds the file extension or the media type. No match raises `Invalid(code="no_ingestor_for_type")` |
| `organon/corpus/pipeline.py` | `run_ingest(conn, subject_dir, source_id, forced_ingestor) -> IngestResult`. Each exception during the ingest records a failed run with the selected ingestor, its version and a typed error code. This step replaces the body of `organon/corpus/ingest_entry.py::ingest_source` of S03A with a call to `run_ingest`, so the `add_source` job ingests the file at once. It also registers `run_ingest` as the handler of the new job kind `ingest`, which `reingest_source` submits |
| `organon/corpus/structure.py` | Pure: `build_tree(lines: list[IngestLine]) -> UnitTree`; `fallback_ranges(passages, params) -> UnitTree` (leaf ranges of at most `leaf_max_words` words, or `leaf_max_seconds` seconds for timed passages) |
| `organon/corpus/size_rules.py` | Pure: `apply_size_rules(tree: UnitTree, params: CorpusParams) -> UnitTree`. A leaf above `leaf_max_words` splits at its child headings when the ingestor gave them, else at passage boundaries into near-equal parts. A leaf below `leaf_min_words` merges with its next sibling under the same parent, or with its previous sibling when it is the last one; repeat until no leaf is below the minimum or the parent has one leaf. Timed leaves use `leaf_min_seconds` and `leaf_max_seconds`. A passage never crosses a leaf |
| `organon/corpus/stable_ids.py` | Pure: `assign_unit_ids(new: UnitTree, old: list[UnitRow]) -> UnitTree` keeps the id of an old unit with the same title path and the same `locator_start` and `locator_end`; other units get `u-` plus 10 random lowercase hex characters. `passage_id(source_id, text, locator, occurrence) -> str` is `p-` plus the first 16 hex characters of the SHA-256 of these four values, one per line: the source id, the normalized text (NFC, white space folded to one space, stripped), the canonical JSON of the locator (sorted keys) and the occurrence. `assign_passage_ids(tree: UnitTree, source_id: str) -> UnitTree` sets the id of each passage of a new detection. The occurrence is the number of earlier passages of the source, in reading order, with the same normalized text and locator (0 for the first). A structure edit keeps the passage ids |
| `organon/corpus/edits.py` | `apply_edit(tree, edit) -> (UnitTree, IdMap)` (pure) and `replay(tree, edits: list[UnitEditRow]) -> UnitTree` (pure); `edit_structure(...)` service that stores the edit and writes `unit_id_map` |
| `organon/corpus/report.py` | Pure: `build_report(lines, tree, ingestor, version, started_at, ended_at) -> IngestReport` |
| `organon/corpus/hooks.py` | `register_after_ingest(fn: Callable[[sqlite3.Connection, str], None])`; the pipeline calls each hook after the write, inside the job |
| `organon/corpus/outline.py` | `get_outline(conn, source_id, depth, with_cards) -> list[UnitNode]`. `minutes` = `words / 200` for documents, `seconds / 60` for media, rounded to one decimal. `card_summary` is `null` until S05B adds cards |
| `organon/corpus/reader.py` | `get_unit`, `get_passage`, `get_context` services |
| `organon/ops/corpus.py` | The operations of §3.3 |
| `plugins/builtin/text/` | The `text` ingestor plugin (§3.5) |

### 3.3 Operations

| Operation | Who | Writes | Input | Output |
|---|---|---|---|---|
| `get_outline` | A, W | no | As the ledger: `{"subject_id", "source_id"?, "depth"?: 1 to 20, "with_cards"?: bool}`; without `source_id`, one root list with the units of each source in the order of `list_sources` | `{"units": [unit]}`, `unit` as the ledger |
| `get_unit` | A, W | no | `{"subject_id", "unit_id", "format": "text" or "passages"}` | As the ledger. For a parent unit, `text` and `passages` hold all its leaves in reading order. With `format = "text"`, `passages` is an empty list |
| `get_passage` | A, W | no | `{"subject_id", "passage_id"}` | `{"passage_id", "unit_id", "ordinal", "text", "locator", "ocr", "unit_path": [titles from the root], "source": <the source object of get_unit>}` |
| `get_context` | A, W | no | `{"subject_id", "passage_id", "before"?: 0 to 10 (default 1), "after"?: 0 to 10 (default 1)}` | `{"center_passage_id", "passages": [{"passage_id", "unit_id", "ordinal", "text", "locator"}]}` in the reading order of the source; neighbors can be in the next or the previous leaf |
| `edit_structure` | A | yes | `{"subject_id", "op": "split" or "merge" or "rename" or "move", "args": {...}, "reason": str (1 to 500)}`. `split`: `{"unit_id", "at_passage_id", "titles": [first, second]}`; `merge`: `{"unit_ids": [two or more siblings in order], "title"}`; `rename`: `{"unit_id", "title"}`; `move`: `{"unit_id", "new_parent_id", "ordinal"}` | `{"edit_id", "new_unit_ids": [...], "map": [{"old_id", "new_ids": [...]}]}` |
| `get_ingest_report` | A | no | `{"subject_id", "source_id"}` | `{"source_id", "ingestor", "ingestor_version", "started_at", "ended_at", "state": "done" or "failed", "structure_origin", "units_per_level": [n for depth 0, 1, ...], "leaf_count", "leaf_words": {"min", "median", "max"}, "leaf_seconds": null or {"min", "median", "max"}, "pages_without_text": [n], "pages_with_ocr": [n], "formulas_failed": [{"page", "message"}], "warnings": [{"code", "message", "locator"}], "error": null or {"code", "message"}}` |
| `reingest_source` | A | yes | `{"subject_id", "source_id", "ingestor"?}` | `{"job_id"}`. Runs the pipeline again on the same raw file |
| `update_corpus_params` | A | yes | `{"subject_id", "leaf_min_words"?: int >= 1, "leaf_max_words"?: int, "leaf_min_seconds"?: int, "leaf_max_seconds"?: int, "numbering_patterns"?: [regular expressions]}` | `{"params": {"leaf_min_words", "leaf_max_words", "leaf_min_seconds", "leaf_max_seconds", "numbering_patterns"}}`. Defaults 1000, 6000, 300, 1800, `[]`. Stored in `param` with keys `corpus.<name>` |

Domain errors (add to `ErrorCode`): `unknown_source` 404, `unknown_unit` 404, `unknown_passage` 404, `no_ingestor_for_type` 422, `invalid_edit` 422 (for example a merge of units with different parents), `schema_violation` 422 (an ingestor line that breaks the output schema; the job fails with this code and the line number), `ingest_failed` 500 (an unexpected exception during the ingest; the message names only the exception class).

The rules of edits:

1. Each edit is stored in `unit_edit` with its `op`, `args_json`, `reason`, `author` (`agent`) and `at`.
2. `unit_id_map` gets one row per old id and new id.
3. After each later detection, `replay` runs the stored edits in `at` order after the size rules. An edit whose unit no longer exists, after the `unit_id_map`, adds the warning `edit_not_applied` with the edit id to the report and is skipped.
4. A split or a merge makes new unit ids; a rename or a move keeps the id.

### 3.4 Tables (migration `0310_corpus_units.sql`)

As [data-model.md §2.1](../../architecture/data-model.md), with these exact definitions:

| Table | Columns and constraints |
|---|---|
| `unit` | `id TEXT PRIMARY KEY`, `source_id TEXT NOT NULL REFERENCES source(id)`, `parent_id TEXT REFERENCES unit(id)`, `ordinal INTEGER NOT NULL`, `title TEXT NOT NULL`, `structure_origin TEXT NOT NULL CHECK (structure_origin IN ('toc','heading','media_chapter','topic_cut','page_range','manual'))`, `locator_start_json TEXT NOT NULL`, `locator_end_json TEXT NOT NULL`, `words INTEGER NOT NULL`, `seconds REAL`, `is_leaf INTEGER NOT NULL CHECK (is_leaf IN (0,1))`, `retired_at TEXT` |
| `unit_edit` | `id TEXT PRIMARY KEY`, `source_id TEXT NOT NULL`, `op TEXT NOT NULL CHECK (op IN ('split','merge','rename','move'))`, `args_json TEXT NOT NULL`, `reason TEXT NOT NULL`, `author TEXT NOT NULL`, `at TEXT NOT NULL` |
| `unit_id_map` | `old_id TEXT NOT NULL`, `new_id TEXT NOT NULL`, `edit_id TEXT`, primary key (`old_id`, `new_id`) |
| `passage` | `id TEXT PRIMARY KEY`, `unit_id TEXT NOT NULL REFERENCES unit(id)`, `ordinal INTEGER NOT NULL`, `text TEXT NOT NULL`, `locator_json TEXT NOT NULL`, `ocr INTEGER NOT NULL DEFAULT 0` |
| `figure` | `id TEXT PRIMARY KEY`, `unit_id TEXT NOT NULL REFERENCES unit(id)`, `file_path TEXT NOT NULL`, `page INTEGER`, `region_json TEXT`, `caption TEXT` |

`passage.id` is unique in the subject because it includes the source id and the occurrence (§3.2).

A new detection retires units that are not in the new tree (`retired_at` set); it never deletes a unit row, because items and schedules can point to it. Passages of retired units are deleted and written again for the new tree. `get_outline` hides retired units.

### 3.5 The `text` ingestor plugin

```text
plugins/builtin/text/
  plugin.json        id "text", version "1.0.0", kind "ingestor", contract "ingestor@1", license "Apache-2.0",
                     worker "worker/ingest.py", kind_fields.file_types [".md", ".markdown", ".txt", "text/markdown", "text/plain"]
  worker/ingest.py
  fixtures/          one Markdown file with two headings and its expected JSON lines
  README.md
```

| Rule | Detail |
|---|---|
| Markdown headings | Each `#` to `######` heading starts a unit; its level gives the parent. `structure_origin` = `heading` |
| Paragraphs | A passage is one paragraph (text between blank lines), split at sentence ends when it has more than 400 tokens. Locator `{"line_start", "line_end"}` (1-based, inclusive) |
| No heading | The ingestor writes passages only, under one unit with the title of the source; the pipeline makes fixed ranges |
| Numbering patterns | A plain text line that matches one of `params.numbering_patterns` (full match) is a heading of level 1 |
| Encoding | UTF-8; a byte order mark is removed |

### 3.6 Must not change

`pscpp/`, `painel/`, `scripts/`, `testes/`, `tools/verify/`, `tests/fixtures/corpus/`, the contract files of S02A in `plugin-kit/contracts/`, the operation shapes of S03A.

## 4. Frameworks and libraries

No new package. It uses jsonschema 4.26.0 (installed by S02A) for the output schema, and the standard library (`hashlib`, `unicodedata`, `statistics`).

## 5. Files to create or change

```text
organon/corpus/__init__.py  ingestor_choice.py  pipeline.py  structure.py  size_rules.py
organon/corpus/stable_ids.py  edits.py  report.py  hooks.py  outline.py  reader.py
organon/ops/corpus.py
organon/store/migrations/0310_corpus_units.sql
organon/errors.py                         new error codes
plugins/builtin/text/plugin.json  worker/ingest.py  fixtures/  README.md
tests/unit/corpus/test_structure.py  test_size_rules.py  test_stable_ids.py  test_edits.py  test_report.py
tests/unit/corpus/test_ingestor_choice.py
tests/unit/plugins/test_text_ingestor.py
tests/integration/test_ingest_pipeline.py  test_corpus_read_api.py  test_structure_edit_api.py
```

## 6. Tests to write first

| Test | Proves |
|---|---|
| `test_structure.py::test_tree_from_heading_lines` | Unit lines with parent references give the nested tree in order |
| `test_structure.py::test_fallback_ranges_cut_at_passage_ends` | Passages only give leaves of at most `leaf_max_words`, origin `page_range` |
| `test_size_rules.py::test_small_leaf_merges_with_next_sibling` | A 40-word leaf merges into the next sibling; the last small leaf merges into the previous one |
| `test_size_rules.py::test_large_leaf_splits_at_passage_ends` | A 13,000-word leaf with `leaf_max_words` 6000 gives three leaves; no passage is cut |
| `test_size_rules.py::test_no_merge_across_parents` | Small leaves under different parents stay apart |
| `test_stable_ids.py::test_same_title_path_and_span_keep_id` | A second detection keeps each unit id |
| `test_stable_ids.py::test_passage_id_is_stable_for_same_text_and_locator` | Same source, text, locator and occurrence give the same id; a change of one of them gives a new id |
| `test_edits.py::test_rename_keeps_id` | Rename changes only the title |
| `test_edits.py::test_merge_makes_new_id_and_map` | Merge of two leaves gives one new leaf and two map rows |
| `test_edits.py::test_replay_after_new_detection` | Edits replayed on a fresh tree give the same titles and leaf count |
| `test_edits.py::test_missing_unit_gives_warning` | Replay of an edit on a missing unit gives `edit_not_applied` |
| `test_report.py::test_counts_and_leaf_sizes` | `units_per_level`, `leaf_count` and min, median and max words are correct for a fixed tree |
| `test_ingestor_choice.py::test_forced_then_default_then_file_type` | The order of §3.2 |
| `test_text_ingestor.py::test_markdown_headings_and_line_locators` | The plugin fixture gives the expected JSON lines |
| `test_ingest_pipeline.py::test_bad_output_line_fails_job_with_schema_violation` | A stub ingestor that writes a passage without `text` gives a failed job with code `schema_violation` |
| `test_ingest_pipeline.py::test_after_ingest_hook_runs` | A registered hook gets the source id |
| `test_corpus_read_api.py::test_unit_text_equals_joined_passages` | `get_unit` text is the passages joined with blank lines |
| `test_corpus_read_api.py::test_context_crosses_leaf_boundary` | `get_context` of the last passage of a leaf with `after` 1 returns the first passage of the next leaf |
| `test_structure_edit_api.py::test_edit_survives_reingest` | After `reingest_source`, the renamed and the merged units keep their state |

## 7. VALs

Setup: [protocol §3](../verification-protocol.md#3-setup-from-a-clean-clone) with `STEP=S03B`, then `serve.sh start`. Then the corpus plan of this step:

```bash
cat > "$WORK/corpus_md.json" <<'JSON'
{"steps": [
  {"op": "create_subject", "body": {"title": "Spanish", "language": "es"}, "save": {"subject": ".subject_id"}},
  {"op": "update_corpus_params", "body": {"subject_id": "${subject}", "leaf_min_words": 50}, "expect": ".params.leaf_min_words == 50"},
  {"op": "add_source", "body": {"subject_id": "${subject}", "file_path": "${PWD}/tests/fixtures/corpus/es-quijote.md", "type": "text", "language": "es", "title": "Don Quijote, capítulos 1 a 3"}, "save": {"source": ".source_id", "job": ".job_id"}},
  {"op": "get_job", "body": {"job_id": "${job}"}, "until": ".state == \"done\"", "timeout_s": 300},
  {"op": "get_outline", "body": {"subject_id": "${subject}", "source_id": "${source}"},
   "save": {"leaf1": "[.. | objects | select(.is_leaf == true)][0].unit_id", "leaf2": "[.. | objects | select(.is_leaf == true)][1].unit_id", "leaf3": "[.. | objects | select(.is_leaf == true)][2].unit_id"}}
]}
JSON
run_val.sh VAL_DEV_S03B_0 -- "apiseq.py $WORK/corpus_md.json --vars $EVIDENCE/vars.json"
export SUBJECT=$(jq -r .subject $EVIDENCE/vars.json) SOURCE=$(jq -r .source $EVIDENCE/vars.json)
api() { curl -sf -X POST -H 'content-type: application/json' -d "$2" "http://127.0.0.1:$ORGANON_PORT/api/v1/$1"; }
export -f api
```

`VAL_DEV_S03B_0` is the setup. When it fails, every VAL of the step fails.

```gherkin
Scenario: VAL_DEV_S03B_1 A Markdown source gives the expected unit tree
  # covers: SYS_STUDY_TextExtraction, SYS_STUDY_UnitSplit, SYS_STUDY_CorpusOutline
  Given the Markdown fixture is ingested with leaf_min_words 50
  When the verifier reads the outline of the source
  Then the leaf titles, the leaf count and the parent of each leaf equal the oracle file
  And each unit has an id, a title, a locator, a size and minutes
```

```bash
run_val.sh VAL_DEV_S03B_1.1 -- "api get_outline '{\"subject_id\": \"$SUBJECT\", \"source_id\": \"$SOURCE\"}' > $EVIDENCE/outline.json"
run_val.sh VAL_DEV_S03B_1.2 -- "jq -e --slurpfile e tests/fixtures/corpus/expected/es-quijote-md.json '[.. | objects | select(.is_leaf == true) | .title] == \$e[0].leaf_titles' $EVIDENCE/outline.json"
run_val.sh VAL_DEV_S03B_1.3 -- "jq -e --slurpfile e tests/fixtures/corpus/expected/es-quijote-md.json '([.. | objects | select(.is_leaf == true)] | length) == \$e[0].leaf_count' $EVIDENCE/outline.json"
run_val.sh VAL_DEV_S03B_1.4 -- "jq -e --slurpfile e tests/fixtures/corpus/expected/es-quijote-md.json '([.. | objects | select(has(\"children\")) | . as \$p | .children[] | select(.is_leaf == true) | {(.title): \$p.title}] | add) == \$e[0].parents' $EVIDENCE/outline.json"
run_val.sh VAL_DEV_S03B_1.5 -- "jq -e '[.. | objects | select(has(\"unit_id\"))] | all((.unit_id | length) > 0 and (.title | length) > 0 and .locator_start.line_start >= 1 and .locator_end.line_end >= .locator_start.line_start and .words > 0 and .minutes > 0 and (.structure_origin == \"heading\"))' $EVIDENCE/outline.json"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S03B_2 The full text of a unit comes in reading order with passage ids and locators
  # covers: SYS_STUDY_UnitRead, SYS_STUDY_TextExtraction
  Given the Markdown fixture is ingested
  When the verifier reads the first leaf unit with format passages and with format text
  Then the first passage holds the text "En un lugar de la Mancha"
  And the passages are in order with ids and line locators
  And the text equals the passages joined with one blank line
  And the source object has its origin and its hash
```

```bash
L1=$(jq -r .leaf1 $EVIDENCE/vars.json)
run_val.sh VAL_DEV_S03B_2.1 -- "api get_unit '{\"subject_id\": \"$SUBJECT\", \"unit_id\": \"$L1\", \"format\": \"passages\"}' > $EVIDENCE/unit_p.json && api get_unit '{\"subject_id\": \"$SUBJECT\", \"unit_id\": \"$L1\", \"format\": \"text\"}' > $EVIDENCE/unit_t.json"
run_val.sh VAL_DEV_S03B_2.2 -- "jq -e '.passages[0].text | contains(\"En un lugar de la Mancha\")' $EVIDENCE/unit_p.json"
run_val.sh VAL_DEV_S03B_2.3 -- "jq -e '[.passages[].ordinal] == ([.passages[].ordinal] | sort) and (.passages | all((.passage_id | startswith(\"p-\")) and .locator.line_start >= 1))' $EVIDENCE/unit_p.json"
run_val.sh VAL_DEV_S03B_2.4 -- "jq -e --slurpfile t $EVIDENCE/unit_t.json '([.passages[].text] | join(\"\n\n\")) == \$t[0].text' $EVIDENCE/unit_p.json"
run_val.sh VAL_DEV_S03B_2.5 -- "jq -e --arg h \$(sha256sum tests/fixtures/corpus/es-quijote.md | cut -d' ' -f1) '.source.sha256 == \$h and (.source.origin_path | endswith(\"es-quijote.md\")) and (.path | length) == 2' $EVIDENCE/unit_p.json"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S03B_3 One passage and its neighbors
  # covers: SYS_STUDY_UnitRead
  Given the first passage of the first leaf unit
  When the verifier reads it with get_passage and with get_context (before 0, after 2)
  Then get_passage gives its text, locator, unit path and source
  And get_context gives 3 passages in order, the first one the same passage
```

```bash
P1=$(jq -r '.passages[0].passage_id' $EVIDENCE/unit_p.json)
run_val.sh VAL_DEV_S03B_3.1 -- "api get_passage '{\"subject_id\": \"$SUBJECT\", \"passage_id\": \"$P1\"}' | jq -e '(.text | contains(\"En un lugar de la Mancha\")) and (.unit_path | length) == 2 and .source.source_id == \"$SOURCE\" and .locator.line_start >= 1'"
run_val.sh VAL_DEV_S03B_3.2 -- "api get_context '{\"subject_id\": \"$SUBJECT\", \"passage_id\": \"$P1\", \"before\": 0, \"after\": 2}' | jq -e '.center_passage_id == \"$P1\" and (.passages | length) == 3 and .passages[0].passage_id == \"$P1\"'"
run_val.sh VAL_DEV_S03B_3.3 -- "test \$(curl -s -o /dev/null -w '%{http_code}' -X POST -H 'content-type: application/json' -d '{\"subject_id\": \"$SUBJECT\", \"passage_id\": \"p-0000000000000000\"}' http://127.0.0.1:$ORGANON_PORT/api/v1/get_passage) = 404"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S03B_4 Size rules merge small leaves under one parent
  # covers: SYS_STUDY_UnitSplit
  Given a new subject with leaf_min_words 100000
  When the Markdown fixture is ingested
  Then each chapter has exactly one leaf, so the leaf count is 3
```

```bash
sed -e 's/"leaf_min_words": 50/"leaf_min_words": 100000/' -e 's/\.params\.leaf_min_words == 50/.params.leaf_min_words == 100000/' "$WORK/corpus_md.json" > "$WORK/corpus_md_big.json"
run_val.sh VAL_DEV_S03B_4.1 -- "apiseq.py $WORK/corpus_md_big.json --vars $EVIDENCE/vars_big.json"
BIG=$(jq -r .subject $EVIDENCE/vars_big.json)
run_val.sh VAL_DEV_S03B_4.2 -- "api get_outline '{\"subject_id\": \"$BIG\"}' | jq -e '([.. | objects | select(.is_leaf == true)] | length) == 3'"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S03B_5 The ingestion report states how the structure was made
  # covers: SYS_STUDY_IngestReport, SYS_STUDY_SourceFormats
  Given the Markdown fixture is ingested
  When the verifier reads the ingestion report
  Then it names the text ingestor and its version, the structure origin, the units per level, the leaf sizes, the pages without text and the warnings
```

```bash
run_val.sh VAL_DEV_S03B_5 -- "api get_ingest_report '{\"subject_id\": \"$SUBJECT\", \"source_id\": \"$SOURCE\"}' | tee $EVIDENCE/report.json | jq -e --slurpfile e tests/fixtures/corpus/expected/es-quijote-md.json '.state == \"done\" and .ingestor == \"text\" and .ingestor_version == \"1.0.0\" and .structure_origin == \"heading\" and .units_per_level[0] == 3 and .leaf_count == \$e[0].leaf_count and .leaf_words.min <= .leaf_words.median and .leaf_words.median <= .leaf_words.max and .leaf_words.min > 0 and .pages_without_text == [] and (.warnings | type == \"array\")'"
```

Pass condition: exit 0.

```gherkin
Scenario: VAL_DEV_S03B_6 A new detection keeps unit ids and passage ids
  # covers: SYS_STUDY_UnitSplit
  Given the Markdown fixture is ingested
  When the verifier runs reingest_source and waits for the job
  Then the unit ids and the passage ids of the first leaf are the same as before
```

```bash
run_val.sh VAL_DEV_S03B_6.1 -- "J=\$(api reingest_source '{\"subject_id\": \"$SUBJECT\", \"source_id\": \"$SOURCE\"}' | jq -r .job_id); for i in \$(seq 1 300); do S=\$(api get_job \"{\\\"job_id\\\": \\\"\$J\\\"}\" | jq -r .state); [ \"\$S\" = done ] && exit 0; [ \"\$S\" = failed ] && exit 1; sleep 1; done; exit 1"
run_val.sh VAL_DEV_S03B_6.2 -- "api get_outline '{\"subject_id\": \"$SUBJECT\", \"source_id\": \"$SOURCE\"}' | jq -e --slurpfile o $EVIDENCE/outline.json '[.. | objects | select(has(\"unit_id\")) | .unit_id] == [\$o[0] | .. | objects | select(has(\"unit_id\")) | .unit_id]'"
run_val.sh VAL_DEV_S03B_6.3 -- "api get_unit '{\"subject_id\": \"$SUBJECT\", \"unit_id\": \"$L1\", \"format\": \"passages\"}' | jq -e --slurpfile u $EVIDENCE/unit_p.json '[.passages[].passage_id] == [\$u[0].passages[].passage_id]'"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S03B_7 A structure edit is stored with its reason and survives a new detection
  # covers: SYS_STUDY_StructureEdit
  Given the Markdown fixture is ingested
  When the agent renames the first leaf to "Hidalgo" with a reason
  And the agent merges the second and the third leaf into "Rocinante y Dulcinea"
  And the verifier runs reingest_source
  Then the outline has the leaf "Hidalgo" with the old id of the first leaf
  And the outline has one leaf "Rocinante y Dulcinea" with the new id of the merge, and no leaf with the old ids
  And the merge response maps each old id to the new id
```

```bash
L2=$(jq -r .leaf2 $EVIDENCE/vars.json); L3=$(jq -r .leaf3 $EVIDENCE/vars.json)
run_val.sh VAL_DEV_S03B_7.1 -- "api edit_structure '{\"subject_id\": \"$SUBJECT\", \"op\": \"rename\", \"args\": {\"unit_id\": \"$L1\", \"title\": \"Hidalgo\"}, \"reason\": \"shorter title\"}' | jq -e '.new_unit_ids == [\"$L1\"]'"
run_val.sh VAL_DEV_S03B_7.2 -- "api edit_structure '{\"subject_id\": \"$SUBJECT\", \"op\": \"merge\", \"args\": {\"unit_ids\": [\"$L2\", \"$L3\"], \"title\": \"Rocinante y Dulcinea\"}, \"reason\": \"one study session\"}' > $EVIDENCE/merge.json && jq -e '(.new_unit_ids | length) == 1 and ([.map[].old_id] | sort) == ([\"$L2\", \"$L3\"] | sort) and ([.map[].new_ids[0]] | unique) == .new_unit_ids' $EVIDENCE/merge.json"
run_val.sh VAL_DEV_S03B_7.3 -- "J=\$(api reingest_source '{\"subject_id\": \"$SUBJECT\", \"source_id\": \"$SOURCE\"}' | jq -r .job_id); for i in \$(seq 1 300); do S=\$(api get_job \"{\\\"job_id\\\": \\\"\$J\\\"}\" | jq -r .state); [ \"\$S\" = done ] && exit 0; [ \"\$S\" = failed ] && exit 1; sleep 1; done; exit 1"
run_val.sh VAL_DEV_S03B_7.4 -- "N=\$(jq -r '.new_unit_ids[0]' $EVIDENCE/merge.json); api get_outline '{\"subject_id\": \"$SUBJECT\", \"source_id\": \"$SOURCE\"}' | jq -e --arg n \"\$N\" '[.. | objects | select(.is_leaf == true)] as \$l | (\$l | any(.unit_id == \"$L1\" and .title == \"Hidalgo\")) and (\$l | any(.unit_id == \$n and .title == \"Rocinante y Dulcinea\")) and (\$l | all(.unit_id != \"$L2\" and .unit_id != \"$L3\"))'"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S03B_8 The text ingestor is a confirmed built-in plugin on the ingestor contract
  # covers: SYS_STUDY_SourceFormats
  Given the server runs
  When the verifier lists the plugins
  Then the text ingestor is listed with kind ingestor, contract ingestor@1 and state confirmed
  And it passes the offline checks of the kit
```

```bash
run_val.sh VAL_DEV_S03B_8.1 -- "api list_plugins '{}' | jq -e '.plugins | any(.plugin_id == \"text\" and .kind == \"ingestor\" and .state == \"confirmed\")'"
run_val.sh VAL_DEV_S03B_8.2 -- "organon plugin check plugins/builtin/text > $EVIDENCE/text_check.json; jq -e '.checks | length > 0 and all(.status != \"failed\")' $EVIDENCE/text_check.json"
run_val.sh VAL_DEV_S03B_8.3 -- "jq -e '.contract == \"ingestor@1\"' plugins/builtin/text/plugin.json"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S03B_9 The unit and integration tests pass
  # covers: SYS_STUDY_UnitSplit, SYS_STUDY_StructureEdit, SYS_STUDY_IngestReport
  Given the clean clone
  When the verifier runs pytest
  Then no test fails
```

```bash
run_val.sh VAL_DEV_S03B_9 -- "python -m pytest -q tests testes"
```

Pass condition: exit 0.

After the last VAL: `serve.sh stop`.

## 8. Out of scope

- PDF, PPTX, EPUB, HTML, media and Docling ingestors (S03C, S03D, S04A, S15A).
- Topic cuts with embeddings (S04A adds them for media; documents without headings use fixed ranges here).
- Indexing and search (S05A registers an after-ingest hook), unit cards and `card_summary` (S05B).
- The Corpus section in the browser (S03E).
