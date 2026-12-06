# S03C: PDF ingestor with OCR and layout mode

Wave 5. Model class: low-budget implementer (reuse of `scripts/ingest.py` behind the ingestor contract). Size: M. Slice: 3.

## 1. Goal

Add the built-in `pdf` ingestor plugin. It reads a PDF with a text layer, uses the embedded outline when there is one, finds headings from font size and bold text when there is none, reads two-column pages in layout mode, runs OCR on pages without text, and gives each passage its PDF page, its printed page label and its character span.
Add the extraction test that chooses the default PDF ingestor.

- System requirements delivered: `SYS_STUDY_TextExtraction` (documents with page numbers).
- Acceptance scenarios moved forward: `VAL_STUDY_SetUpPathWithAgent` (a PDF source), `VAL_STUDY_ItemTracesToSource` (page locators).

## 2. Depends on

| Step | What it gives |
|---|---|
| S03B | The ingest pipeline, the output schema check, the report, `update_corpus_params`, `reingest_source`, the outline and unit operations, the locator shapes |
| S03A | `add_source` with `duplicate` |
| S02D | Built-in plugin registration (state `confirmed`) and the worker protocol |

## 3. Architecture slice

Components: `CMP_BuiltinIngestors`, `CMP_IngestPipeline` (no change to its code).
Read first: [corpus-pipeline.md §3, §4, §7](../../architecture/corpus-pipeline.md), the [README ledger](../README.md#81-interface-ledger) rows Locator and Ingestor output, and the existing code to reuse: `scripts/ingest.py` (two-column detection, layout extraction, OCR with RapidOCR, printed page labels) and `pscpp/livros.py` (headings from font size and bold).

### 3.1 The plugin

```text
plugins/builtin/pdf/
  plugin.json       id "pdf", version "1.0.0", kind "ingestor", contract "ingestor@1", license "Apache-2.0",
                    worker "worker/ingest.py", kind_fields.file_types [".pdf", "application/pdf"]
  worker/ingest.py      the worker entry: method "ingest"
  worker/layout.py      two-column detection and text per page (from scripts/ingest.py)
  worker/headings.py    headings from font size, bold and numbering patterns (from pscpp/livros.py)
  worker/ocr.py         RapidOCR for pages with less than 40 characters of text
  worker/labels.py      printed page labels: PDF page labels first, then a number found in the header or footer
  fixtures/             a two-page PDF and its expected JSON lines
  README.md
```

| Rule | Detail |
|---|---|
| Text layer | Markdown per page with `pymupdf4llm.to_markdown(page_chunks=True)`; layout mode (`pymupdf_layout`) when the two-column test of `scripts/ingest.py` is true for the page |
| Outline | When `doc.get_toc()` is not empty, each entry is a unit; its level gives the parent; `structure_origin` = `toc`; `locator_start.page` = the outline page |
| Headings | Without an outline: a line is a heading when its font size is at least 1.2 times the median body size, or it is bold and matches a numbering pattern of `params.numbering_patterns` or the default patterns `^\d+(\.\d+)*\s` and `^(Cap[ií]tulo|Chapter)\s+\S+`. Size order gives the level. `structure_origin` = `heading` |
| OCR | A page with less than 40 characters of text gets OCR with RapidOCR. Its passages have `"ocr": true`. The page goes to `pages_without_text` through a warning `page_without_text`, and to `pages_with_ocr` through a warning `page_ocr` (the report of S03B collects both by code) |
| Passages | Paragraphs of 100 to 400 tokens inside one leaf; a passage can cross a page break, then its locator has `page_end` |
| Locator | `{"page": 1-based PDF page, "page_label": printed label, "char_start", "char_end"}` in the Markdown text of that page |
| Ready text layer | When the subject parameter `corpus.text_layer.<sha256 of the raw file>` names a text file (the converted sources `fontes/*.md` of the existing installation, with `<!-- p.N impressa=X -->` marks), the pipeline passes it as `params.text_layer_path`, and the ingestor uses that text and its page marks instead of the extraction. A unit test covers it; no VAL needs the existing data |

### 3.2 Extraction test

`organon/corpus/extraction_test.py` with the command `organon corpus extraction-test --fixtures tests/fixtures/corpus --out <file.json>`.

1. For each installed and confirmed PDF ingestor, ingest `es-quijote-headings.pdf` into a temporary subject (`leaf_min_words` 50).
2. Count the correct headings: titles of the outline that equal a leaf title or a parent title of `expected/es-quijote-headings-pdf.json`.
3. Write `{"fixtures": [...], "ingestors": [{"id", "version", "correct_headings", "expected_headings", "seconds"}], "chosen": "<id>"}`. The chosen ingestor has the most correct headings; a tie keeps `pdf`.
4. The command writes the result also to `docs/analises/extraction-test-pdf.md` (a table) when `--write-doc` is given.

The default PDF ingestor is the code constant `DEFAULT_PDF_INGESTOR` in `organon/corpus/ingestor_choice.py`, set to the chosen id of the committed report. In this step it is `pdf`. When the default is not installed at run time, the pipeline uses `pdf` and adds the warning `default_ingestor_unavailable`.

### 3.3 Must not change

`scripts/ingest.py`, `pscpp/livros.py` (copy the logic; the existing installation keeps its files), the pipeline modules of S03B except `ingestor_choice.py`, `tools/verify/`, `tests/fixtures/corpus/`.

## 4. Frameworks and libraries

pymupdf 2.2, pymupdf4llm 2.2, pymupdf_layout 2.2, rapidocr-onnxruntime 1.4.4. Add them to the default dependencies of `pyproject.toml`.

## 5. Files to create or change

```text
plugins/builtin/pdf/...                       as §3.1
organon/corpus/extraction_test.py
organon/corpus/ingestor_choice.py             DEFAULT_PDF_INGESTOR
organon/cli.py                                organon corpus extraction-test
pyproject.toml                                the four packages
docs/analises/extraction-test-pdf.md          the report of this step
tests/unit/plugins/pdf/test_layout.py  test_headings.py  test_labels.py  test_ocr_trigger.py
tests/integration/test_pdf_ingest.py  test_extraction_test.py
```

## 6. Tests to write first

| Test | Proves |
|---|---|
| `test_headings.py::test_bold_numbered_line_is_heading` | A bold "1.1 Title" line at body size is a level-2 heading |
| `test_headings.py::test_large_font_is_heading` | A 16 pt line over 11 pt body is a heading of level 1 |
| `test_headings.py::test_numbering_patterns_from_params` | A pattern `^Artículo \d+` from the params makes headings |
| `test_layout.py::test_two_columns_read_left_then_right` | A generated two-column page gives the left column text before the right column text |
| `test_labels.py::test_printed_label_from_footer` | A page with the number "17" in the footer gets `page_label` "17" |
| `test_ocr_trigger.py::test_page_under_40_characters_gets_ocr` | The OCR function is called only for the page with less than 40 characters (stub OCR) |
| `test_pdf_ingest.py::test_toc_pdf_units_and_first_pages` | The TOC fixture gives the oracle leaf titles and first pages |
| `test_pdf_ingest.py::test_passage_over_page_break_has_page_end` | A paragraph that goes over a page break has `page_end` |
| `test_extraction_test.py::test_only_pdf_installed_chooses_pdf` | With one ingestor the result chooses `pdf` |
| `test_pdf_ingest.py::test_ready_text_layer_with_page_marks` | A text file with `<!-- p.3 impressa=17 -->` marks gives passages on page 3 with the label "17" |

## 7. VALs

Setup: [protocol §3](../verification-protocol.md#3-setup-from-a-clean-clone) with `STEP=S03C`, then `serve.sh start`, then:

```bash
api() { curl -sf -X POST -H 'content-type: application/json' -d "$2" "http://127.0.0.1:$ORGANON_PORT/api/v1/$1"; }
export -f api
ingest_plan() {
cat > "$WORK/$1.json" <<JSON
{"steps": [
  {"op": "create_subject", "body": {"title": "Spanish $1", "language": "es"}, "save": {"subject": ".subject_id"}},
  {"op": "update_corpus_params", "body": {"subject_id": "\${subject}", "leaf_min_words": 50}},
  {"op": "add_source", "body": {"subject_id": "\${subject}", "file_path": "$PWD/tests/fixtures/corpus/$2", "type": "pdf", "language": "es", "title": "$2"}, "save": {"source": ".source_id", "job": ".job_id"}},
  {"op": "get_job", "body": {"job_id": "\${job}"}, "until": ".state == \"done\"", "timeout_s": 600},
  {"op": "get_outline", "body": {"subject_id": "\${subject}", "source_id": "\${source}"}}
]}
JSON
}
ingest_plan toc es-quijote-toc.pdf; ingest_plan head es-quijote-headings.pdf; ingest_plan scan es-quijote-scanned.pdf
run_val.sh VAL_DEV_S03C_0.1 -- "apiseq.py $WORK/toc.json --vars $EVIDENCE/toc.json"
run_val.sh VAL_DEV_S03C_0.2 -- "apiseq.py $WORK/head.json --vars $EVIDENCE/head.json"
run_val.sh VAL_DEV_S03C_0.3 -- "apiseq.py $WORK/scan.json --vars $EVIDENCE/scan.json"
for k in toc head scan; do
  S=$(jq -r .subject $EVIDENCE/$k.json); R=$(jq -r .source $EVIDENCE/$k.json)
  api get_outline "{\"subject_id\": \"$S\", \"source_id\": \"$R\"}" > "$EVIDENCE/outline_$k.json"
  api get_ingest_report "{\"subject_id\": \"$S\", \"source_id\": \"$R\"}" > "$EVIDENCE/report_$k.json"
done
```

`VAL_DEV_S03C_0` is the setup. When it fails, every VAL of the step fails.

```gherkin
Scenario: VAL_DEV_S03C_1 A PDF with an outline gives the oracle tree with page numbers
  # covers: SYS_STUDY_TextExtraction
  Given the TOC fixture PDF is ingested with the pdf ingestor
  When the verifier reads the outline
  Then the leaf titles, the parents and the first page of each leaf equal the oracle file
  And the structure origin is toc and each locator has a page label
```

```bash
E=tests/fixtures/corpus/expected/es-quijote-toc-pdf.json
run_val.sh VAL_DEV_S03C_1.1 -- "jq -e --slurpfile e $E '[.. | objects | select(.is_leaf == true) | .title] == \$e[0].leaf_titles' $EVIDENCE/outline_toc.json"
run_val.sh VAL_DEV_S03C_1.2 -- "jq -e --slurpfile e $E '([.. | objects | select(has(\"children\")) | . as \$p | .children[] | select(.is_leaf == true) | {(.title): \$p.title}] | add) == \$e[0].parents' $EVIDENCE/outline_toc.json"
run_val.sh VAL_DEV_S03C_1.3 -- "jq -e --slurpfile e $E '([.. | objects | select(.is_leaf == true) | {(.title): .locator_start.page}] | add) == \$e[0].leaf_first_page' $EVIDENCE/outline_toc.json"
run_val.sh VAL_DEV_S03C_1.4 -- "jq -e '.ingestor == \"pdf\" and .structure_origin == \"toc\"' $EVIDENCE/report_toc.json && jq -e '[.. | objects | select(has(\"unit_id\"))] | all(.locator_start.page_label != null and .locator_start.page >= 1)' $EVIDENCE/outline_toc.json"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S03C_2 A PDF without an outline gives its tree from the headings
  # covers: SYS_STUDY_TextExtraction
  Given the headings fixture PDF (no outline, bold numbered headings) is ingested
  When the verifier reads the outline and the report
  Then the leaf titles and the parents equal the oracle file and the structure origin is heading
```

```bash
E=tests/fixtures/corpus/expected/es-quijote-headings-pdf.json
run_val.sh VAL_DEV_S03C_2.1 -- "jq -e --slurpfile e $E '[.. | objects | select(.is_leaf == true) | .title] == \$e[0].leaf_titles' $EVIDENCE/outline_head.json"
run_val.sh VAL_DEV_S03C_2.2 -- "jq -e --slurpfile e $E '([.. | objects | select(has(\"children\")) | . as \$p | .children[] | select(.is_leaf == true) | {(.title): \$p.title}] | add) == \$e[0].parents' $EVIDENCE/outline_head.json"
run_val.sh VAL_DEV_S03C_2.3 -- "jq -e '.structure_origin == \"heading\"' $EVIDENCE/report_head.json"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S03C_3 A page without a text layer gets OCR and is in the report
  # covers: SYS_STUDY_TextExtraction
  Given the scanned fixture PDF (page 2 is an image only) is ingested
  When the verifier reads the report and the passages
  Then the report lists page 2 in pages_without_text and in pages_with_ocr
  And the passages of page 2 have the OCR flag and more than 100 characters of text in total
```

```bash
run_val.sh VAL_DEV_S03C_3.1 -- "jq -e '.pages_without_text == [2] and .pages_with_ocr == [2]' $EVIDENCE/report_scan.json"
run_val.sh VAL_DEV_S03C_3.2 -- "S=\$(jq -r .subject $EVIDENCE/scan.json); for U in \$(jq -r '.. | objects | select(.is_leaf == true) | .unit_id' $EVIDENCE/outline_scan.json); do api get_unit \"{\\\"subject_id\\\": \\\"\$S\\\", \\\"unit_id\\\": \\\"\$U\\\", \\\"format\\\": \\\"passages\\\"}\"; done | jq -s -e '[.[].passages[] | select(.locator.page == 2 or .locator.page_end == 2)] | (length > 0) and all(.ocr == true) and (map(.text) | join(\" \") | length) > 100'"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S03C_4 The same PDF twice gives one source
  # covers: SYS_STUDY_TextExtraction
  Given the TOC fixture PDF is in the corpus
  When the agent adds the same file again
  Then the response has duplicate true and the same source id
```

```bash
run_val.sh VAL_DEV_S03C_4 -- "S=\$(jq -r .subject $EVIDENCE/toc.json); R=\$(jq -r .source $EVIDENCE/toc.json); api add_source \"{\\\"subject_id\\\": \\\"\$S\\\", \\\"file_path\\\": \\\"$PWD/tests/fixtures/corpus/es-quijote-toc.pdf\\\", \\\"type\\\": \\\"pdf\\\", \\\"language\\\": \\\"es\\\", \\\"title\\\": \\\"again\\\"}\" | jq -e --arg r \"\$R\" '.duplicate == true and .source_id == \$r'"
```

Pass condition: exit 0.

```gherkin
Scenario: VAL_DEV_S03C_5 The extraction test chooses the default PDF ingestor
  # covers: SYS_STUDY_TextExtraction
  Given only the pdf ingestor is installed
  When the verifier runs the extraction test
  Then the result chooses pdf, counts the correct headings, and the committed report says the same
```

```bash
run_val.sh VAL_DEV_S03C_5.1 -- "organon corpus extraction-test --fixtures tests/fixtures/corpus --out $EVIDENCE/extraction.json && jq -e '.chosen == \"pdf\" and (.ingestors | any(.id == \"pdf\" and .correct_headings > 0 and .correct_headings <= .expected_headings))' $EVIDENCE/extraction.json"
run_val.sh VAL_DEV_S03C_5.2 -- "grep -q 'pdf' docs/analises/extraction-test-pdf.md && grep -q 'DEFAULT_PDF_INGESTOR = \"pdf\"' organon/corpus/ingestor_choice.py"
```

Pass condition: each command exits 0. In the regression set after S15A, command 2 checks `DEFAULT_PDF_INGESTOR` against the `chosen` value of the committed report instead (S15A changes this VAL text; `limit: step-local` for command 2).

```gherkin
Scenario: VAL_DEV_S03C_6 The pdf ingestor passes the kit checks and the tests pass
  # covers: SYS_STUDY_TextExtraction
  Given the clean clone
  When the verifier runs the kit check on the plugin and pytest
  Then no check and no test fails
```

```bash
run_val.sh VAL_DEV_S03C_6.1 -- "organon plugin check plugins/builtin/pdf > $EVIDENCE/pdf_check.json; jq -e '.checks | all(.status != \"failed\")' $EVIDENCE/pdf_check.json"
run_val.sh VAL_DEV_S03C_6.2 -- "python -m pytest -q tests testes"
```

Pass condition: each command exits 0.

After the last VAL: `serve.sh stop`.

## 8. Out of scope

- Formulas as LaTeX and figures as image files (S15A with Docling).
- PPTX, EPUB and HTML (S03D). Media (S04A).
- Registering the converted sources of the existing installation as sources (S01C and S17B use `text_layer_path`).
