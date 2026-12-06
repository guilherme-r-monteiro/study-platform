# S03D: PPTX, EPUB and HTML ingestors

Wave 5. Model class: low-budget implementer (three small plugins with fixtures). Size: M. Slice: 3.

## 1. Goal

Add three built-in ingestor plugins on the ingestor contract: `pptx` for slide decks, `epub` for e-books and `html` for web pages.
Each one is a plugin like an agent plugin, so the new formats prove the contract: the pipeline of S03B runs them with no change.

- System requirements delivered: `SYS_STUDY_SourceFormats` (one ingestor plugin per new format, each giving units and passages), `SYS_STUDY_TextExtraction` (slides, e-books, web pages).
- Acceptance scenarios moved forward: `VAL_STUDY_SetUpPathWithAgent` (a book and a web page as sources).

## 2. Depends on

| Step | What it gives |
|---|---|
| S03B | The ingest pipeline, `update_corpus_params`, the outline and unit operations, the report, the locator shapes |
| S03A | `add_source` with a URL (HTTP and HTTPS download) and with a local file |
| S02D | Built-in plugin registration (state `confirmed`) and the worker protocol |
| S02A | `organon plugin check` and the ingestor contract |

## 3. Architecture slice

Components: `CMP_BuiltinIngestors`.
Read first: [corpus-pipeline.md §3 and §4](../../architecture/corpus-pipeline.md), [plugin-architecture.md §4.5](../../architecture/plugin-architecture.md), the [README ledger](../README.md#81-interface-ledger) rows Locator and Ingestor output, `pscpp/bibliografia.py` (slide text of the existing installation; copy the text logic, not the slide colors).

### 3.1 The plugins

Each plugin folder has `plugin.json` (version `1.0.0`, kind `ingestor`, contract `ingestor@1`, license `Apache-2.0`, `worker` `worker/ingest.py`), `worker/ingest.py`, `fixtures/` with one small file and its expected JSON lines, and `README.md`.

| Plugin | `kind_fields.file_types` | Structure | Passage | Locator |
|---|---|---|---|---|
| `pptx` | `.pptx`, `application/vnd.openxmlformats-officedocument.presentationml.presentation` | One unit per slide title. A title that matches `^\d+\.\d+` (or a pattern of `params.numbering_patterns`) is level 2 under the last level-1 slide; other titles are level 1. A slide without a title joins the unit of the slide before it. `structure_origin` = `heading` | The bullets and the notes of one slide, as Markdown list text | `{"page": slide number (1-based), "page_label": "slide <n>", "char_start", "char_end"}` |
| `epub` | `.epub`, `application/epub+zip` | The navigation document (EPUB 3 nav or NCX) gives the units and levels; `structure_origin` = `toc`. Without navigation: one unit per spine item with the first heading as title, `structure_origin` = `heading` | Paragraphs of the XHTML, converted to Markdown, 100 to 400 tokens | `{"spine": 1-based spine index, "char_start", "char_end"}` in the Markdown text of that spine item |
| `html` | `.html`, `.htm`, `text/html` | Main content with trafilatura (`output_format="markdown"`, `include_tables=True`); `h1` to `h6` headings give units and levels; `structure_origin` = `heading` | Paragraphs, 100 to 400 tokens | `{"heading_path": [titles from h1], "char_start", "char_end"}` in the extracted Markdown |

Rules for the three:

1. Text is Markdown; tables stay Markdown tables.
2. A passage never crosses a unit.
3. A file that cannot be read gives one `warning` line with the code `unreadable_file` and no unit; the pipeline then fails the job with the same code.
4. No network access in the workers. The `html` ingestor reads the downloaded raw file only.

### 3.2 Must not change

The modules of S03B and S03A, `pscpp/bibliografia.py`, `tools/verify/`, `tests/fixtures/corpus/`.

## 4. Frameworks and libraries

python-pptx 1.0.2, ebooklib 0.21, trafilatura 2.4.0. Add them to the default dependencies of `pyproject.toml`.

## 5. Files to create or change

```text
plugins/builtin/pptx/  plugin.json  worker/ingest.py  fixtures/  README.md
plugins/builtin/epub/  plugin.json  worker/ingest.py  fixtures/  README.md
plugins/builtin/html/  plugin.json  worker/ingest.py  fixtures/  README.md
pyproject.toml
tests/unit/plugins/test_pptx_ingestor.py  test_epub_ingestor.py  test_html_ingestor.py
tests/integration/test_document_ingest.py
```

## 6. Tests to write first

| Test | Proves |
|---|---|
| `test_pptx_ingestor.py::test_numbered_titles_nest_under_chapter_slide` | Titles "Capítulo 1", "1.1", "1.2" give one parent with two leaves |
| `test_pptx_ingestor.py::test_slide_without_title_joins_previous_unit` | Its text is in the unit of the slide before |
| `test_pptx_ingestor.py::test_locator_is_slide_number` | Passages of slide 3 have `page` 3 |
| `test_epub_ingestor.py::test_nav_gives_units_and_levels` | The plugin fixture gives the nav titles in order with `toc` origin |
| `test_epub_ingestor.py::test_spine_locator` | Passages of the second chapter have `spine` 2 |
| `test_html_ingestor.py::test_headings_give_tree_and_heading_path` | `h1` and `h2` give a parent and leaves; locators carry the heading path |
| `test_html_ingestor.py::test_boilerplate_is_removed` | Navigation and footer text of the fixture page are not in any passage |
| `test_document_ingest.py::test_unreadable_file_fails_job_with_code` | A broken `.epub` gives a failed job with `unreadable_file` |

## 7. VALs

Setup: [protocol §3](../verification-protocol.md#3-setup-from-a-clean-clone) with `STEP=S03D`, then `serve.sh start`, then:

```bash
api() { curl -sf -X POST -H 'content-type: application/json' -d "$2" "http://127.0.0.1:$ORGANON_PORT/api/v1/$1"; }
export -f api
python -m http.server 8797 --bind 127.0.0.1 --directory tests/fixtures/corpus > "$EVIDENCE/http.log" 2>&1 & echo $! > "$WORK/http.pid"
plan() {
cat > "$WORK/$1.json" <<JSON
{"steps": [
  {"op": "create_subject", "body": {"title": "Spanish $1", "language": "es"}, "save": {"subject": ".subject_id"}},
  {"op": "update_corpus_params", "body": {"subject_id": "\${subject}", "leaf_min_words": 1}},
  {"op": "add_source", "body": {"subject_id": "\${subject}", $2, "type": "$3", "language": "es", "title": "$1"}, "save": {"source": ".source_id", "job": ".job_id"}},
  {"op": "get_job", "body": {"job_id": "\${job}"}, "until": ".state == \"done\"", "timeout_s": 300}
]}
JSON
}
plan pptx "\"file_path\": \"$PWD/tests/fixtures/corpus/es-quijote.pptx\"" slides
plan epub "\"file_path\": \"$PWD/tests/fixtures/corpus/es-quijote.epub\"" book
plan html "\"url\": \"http://127.0.0.1:8797/es-quijote.html\"" web
for k in pptx epub html; do
  run_val.sh VAL_DEV_S03D_0.$k -- "apiseq.py $WORK/$k.json --vars $EVIDENCE/$k.json"
  S=$(jq -r .subject $EVIDENCE/$k.json); R=$(jq -r .source $EVIDENCE/$k.json)
  api get_outline "{\"subject_id\": \"$S\", \"source_id\": \"$R\"}" > "$EVIDENCE/outline_$k.json"
  api get_ingest_report "{\"subject_id\": \"$S\", \"source_id\": \"$R\"}" > "$EVIDENCE/report_$k.json"
done
check_tree() {
  E=tests/fixtures/corpus/expected/es-quijote-$1.json; O=$EVIDENCE/outline_$1.json
  jq -e --slurpfile e $E '[.. | objects | select(.is_leaf == true) | .title] == $e[0].leaf_titles' $O &&
  jq -e --slurpfile e $E '([.. | objects | select(.is_leaf == true)] | length) == $e[0].leaf_count' $O &&
  jq -e --slurpfile e $E '([.. | objects | select(has("children")) | . as $p | .children[] | select(.is_leaf == true) | {(.title): $p.title}] | add) == $e[0].parents' $O
}
export -f check_tree
```

`VAL_DEV_S03D_0` is the setup. When it fails, every VAL of the step fails. The HTML source comes through the HTTP download of S03A from a local server, so no VAL needs the internet.

```gherkin
Scenario: VAL_DEV_S03D_1 A slide deck gives the oracle tree with slide locators
  # covers: SYS_STUDY_SourceFormats, SYS_STUDY_TextExtraction
  Given the PPTX fixture is ingested
  When the verifier reads the outline and the report
  Then the leaf titles, the count and the parents equal the oracle file
  And the report names the pptx ingestor and each locator has a slide number
```

```bash
run_val.sh VAL_DEV_S03D_1.1 -- "check_tree pptx"
run_val.sh VAL_DEV_S03D_1.2 -- "jq -e '.ingestor == \"pptx\" and .state == \"done\"' $EVIDENCE/report_pptx.json && jq -e '[.. | objects | select(has(\"unit_id\"))] | all(.locator_start.page >= 1 and (.locator_start.page_label | startswith(\"slide \")))' $EVIDENCE/outline_pptx.json"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S03D_2 An e-book gives the oracle tree from its navigation
  # covers: SYS_STUDY_SourceFormats, SYS_STUDY_TextExtraction
  Given the EPUB fixture is ingested
  When the verifier reads the outline, the report and the first leaf
  Then the tree equals the oracle file, the origin is toc, and the first passage holds "En un lugar de la Mancha" with a spine locator
```

```bash
run_val.sh VAL_DEV_S03D_2.1 -- "check_tree epub"
run_val.sh VAL_DEV_S03D_2.2 -- "jq -e '.ingestor == \"epub\" and .structure_origin == \"toc\"' $EVIDENCE/report_epub.json"
run_val.sh VAL_DEV_S03D_2.3 -- "S=\$(jq -r .subject $EVIDENCE/epub.json); U=\$(jq -r '[.. | objects | select(.is_leaf == true)][0].unit_id' $EVIDENCE/outline_epub.json); api get_unit \"{\\\"subject_id\\\": \\\"\$S\\\", \\\"unit_id\\\": \\\"\$U\\\", \\\"format\\\": \\\"passages\\\"}\" | jq -e '(.passages[0].text | contains(\"En un lugar de la Mancha\")) and .passages[0].locator.spine == 1'"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S03D_3 A web page downloaded by URL gives the oracle tree with heading paths
  # covers: SYS_STUDY_SourceFormats, SYS_STUDY_TextExtraction
  Given the HTML fixture is served on 127.0.0.1:8797 and added by its URL
  When the verifier reads the sources, the outline and the first leaf
  Then the source records the URL as its origin, the tree equals the oracle file, and each passage has a heading path
```

```bash
run_val.sh VAL_DEV_S03D_3.1 -- "check_tree html"
run_val.sh VAL_DEV_S03D_3.2 -- "S=\$(jq -r .subject $EVIDENCE/html.json); api list_sources \"{\\\"subject_id\\\": \\\"\$S\\\"}\" | jq -e '.sources[0].origin_url == \"http://127.0.0.1:8797/es-quijote.html\" and .sources[0].ingest_state == \"done\"'"
run_val.sh VAL_DEV_S03D_3.3 -- "S=\$(jq -r .subject $EVIDENCE/html.json); U=\$(jq -r '[.. | objects | select(.is_leaf == true)][0].unit_id' $EVIDENCE/outline_html.json); api get_unit \"{\\\"subject_id\\\": \\\"\$S\\\", \\\"unit_id\\\": \\\"\$U\\\", \\\"format\\\": \\\"passages\\\"}\" | jq -e '(.passages | length) > 0 and (.passages | all((.locator.heading_path | length) >= 1))'"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S03D_4 Each new format is an ingestor plugin that passes the kit checks
  # covers: SYS_STUDY_SourceFormats
  Given the server runs
  When the verifier lists the plugins and runs the kit check on each new plugin
  Then pptx, epub and html are confirmed ingestors on ingestor@1 and no check fails
```

```bash
run_val.sh VAL_DEV_S03D_4.1 -- "api list_plugins '{}' | jq -e '[.plugins[] | select(.kind == \"ingestor\" and .state == \"confirmed\") | .plugin_id] as \$i | ([\"pptx\", \"epub\", \"html\"] - \$i) == []'"
run_val.sh VAL_DEV_S03D_4.2 -- "for p in pptx epub html; do jq -e '.contract == \"ingestor@1\"' plugins/builtin/\$p/plugin.json && organon plugin check plugins/builtin/\$p > $EVIDENCE/check_\$p.json && jq -e '.checks | all(.status != \"failed\")' $EVIDENCE/check_\$p.json || exit 1; done"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S03D_5 The tests pass
  # covers: SYS_STUDY_SourceFormats
  Given the clean clone
  When the verifier runs pytest
  Then no test fails
```

```bash
run_val.sh VAL_DEV_S03D_5 -- "python -m pytest -q tests testes"
kill "$(cat "$WORK/http.pid")"
```

Pass condition: exit 0.

After the last VAL: `serve.sh stop`.

## 8. Out of scope

- PDF (S03C), media (S04A), Docling (S15A).
- Figures from EPUB and HTML images (a later change; S15A covers PDF figures).
- Courses as a parent source with many children: `add_source` with `parent_id` (S03A) already groups them.
