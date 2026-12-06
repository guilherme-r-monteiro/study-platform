# S15A: Docling ingestor, formulas and figures

Wave 6. Model class: low-budget implementer (a plugin around Docling, with fixtures). Size: M. Slice: 15.

## 1. Goal

Add the built-in `pdf-docling` ingestor plugin. It keeps each formula of a PDF as LaTeX and each table as a Markdown table, and it extracts each figure as an image file with its page, its region and its caption, linked to its leaf unit.
Docling and PyTorch are large, so they install only when a subject needs them, as the optional extra `docling` ([decision 0024](../../decisions/0024-large-packages-on-demand.md)). Without the extra, the ingestor gives a typed error that names the install command.
Run the extraction test again with both PDF ingestors, and keep the default PDF ingestor that it chooses.

- System requirements delivered: `SYS_STUDY_FormulaExtraction`, `SYS_STUDY_UnitFigures`.
- Acceptance scenarios moved forward: `VAL_STUDY_SetUpPathWithAgent` (PDF sources with formulas), `VAL_STUDY_ItemTracesToSource` (figures with their units).

## 2. Depends on

| Step | What it gives |
|---|---|
| S03C | The `pdf` ingestor, the extraction test `organon corpus extraction-test`, `DEFAULT_PDF_INGESTOR` and the fallback warning `default_ingestor_unavailable` |
| S03B | The pipeline, the `figure` table, the `formulas_failed` field of the report, `get_unit` with `figures` |
| S02D | Built-in plugin registration and the worker protocol |
| S01A | The extra `docling` declared empty in `pyproject.toml`; `organon setup` |

## 3. Architecture slice

Components: `CMP_BuiltinIngestors`, `CMP_IngestPipeline` (figures).
Read first: [corpus-pipeline.md §3](../../architecture/corpus-pipeline.md) ("Formulas and tables", "Figures"), [decision 0024](../../decisions/0024-large-packages-on-demand.md), the [README ledger](../README.md#81-interface-ledger) rows Ingestor output and `get_unit`.

### 3.1 The plugin

```text
plugins/builtin/pdf-docling/
  plugin.json       id "pdf-docling", version "1.0.0", kind "ingestor", contract "ingestor@1", license "Apache-2.0",
                    worker "worker/ingest.py", kind_fields.file_types [".pdf", "application/pdf"],
                    needs.services ["docling"]
  worker/ingest.py
  worker/convert.py     Docling conversion and the mapping to ingestor lines
  fixtures/             one page with a formula, a stub conversion result, and its expected JSON lines
  README.md
```

| Rule | Detail |
|---|---|
| Extra check | At the start of each `ingest` request, the worker imports `docling`. On `ImportError` it replies with the error `{"code": "extra_not_installed", "message": "The pdf-docling ingestor needs the optional extra docling. Install it with: pip install -e \".[docling]\""}`. The pipeline fails the job with this code and message, and the report has the same `error` |
| Conversion | `DocumentConverter` with `PdfPipelineOptions(do_formula_enrichment=True, do_table_structure=True, generate_picture_images=True, images_scale=2.0)`; models from `<ORGANON_HOME>/models/docling` (`artifacts_path`), no download at run time |
| Units | Section headers of the Docling document give units and levels (`structure_origin` = `heading`); the embedded outline wins when the PDF has one (`toc`) |
| Text | Markdown per item: formulas as `$...$` inline and `$$...$$` as blocks, tables as Markdown tables |
| Failed formula | A formula item without LaTeX gives a warning `formula_failed` with its page; the report of S03B lists it in `formulas_failed` with the page and the message |
| Figures | Each picture item: PNG written to `out_dir/figures/<n>.png`, one `figure` line with `unit_ref` (the leaf that holds its page and the top of its region), `page`, `region` `[x0, y0, x1, y1]` in PDF points, `caption` (the caption text of the item, or `""`) |
| Locators | As the `pdf` ingestor: `page`, `page_label`, `char_start`, `char_end` |

The pipeline copies each figure file to `files/figures/<source_id>/<n>.png` and writes the `figure` row. `get_unit` gives `url` = `/media/<subject_id>/figures/<source_id>/<n>.png` (the media route of S03A serves the paths under `files/`).

### 3.2 Packaging and setup

| Part | Change |
|---|---|
| `pyproject.toml` | Extra `docling = ["docling==2.156.0"]`. Docling brings its own PyTorch. The default dependencies stay without it |
| `organon/setup_models.py` | A model entry `docling` that `download_all` takes only when `import docling` works; it calls Docling's model download into `<ORGANON_HOME>/models/docling` and stores the hash of each file in `<ORGANON_HOME>/models/docling/MANIFEST.sha256` at the first download; `verify_all` checks it |
| Service `docling` | The host reports it as available when `import docling` works and the model folder passes `verify_all`. The pipeline never picks `pdf-docling` by default when the service is not available |

### 3.3 Fixture and extraction test

- `tools/fixtures/build_formulas.py` builds `tests/fixtures/formulas/formulas.pdf` with matplotlib 3.11.2 (mathtext to PNG, no LaTeX program) and PyMuPDF 2.2: page 1 with the bold heading "1 Energía", body text and the formula `E = mc^2` as an image; page 2 with the heading "2 Fracciones e integrales", the formulas `\frac{a}{b} = c` and `\int_0^1 x^2\,dx = \frac{1}{3}` as images, and the image `tests/fixtures/corpus/drawing.png` with the caption text "Figura 1. Tres cajas y dos flechas" under it.
- `tests/fixtures/formulas/expected.json`: `{"leaf_titles": ["1 Energía", "2 Fracciones e integrales"], "formula_patterns": ["mc\\^\\{?2\\}?", "\\\\frac\\{?a\\}?\\{?b\\}?", "\\\\int_\\{?0\\}?\\^\\{?1\\}?"], "figures": [{"caption_contains": "Figura 1", "leaf_title": "2 Fracciones e integrales", "page": 2}]}`.
- `tests/fixtures/formulas/LICENSES.md`: built by the project, Apache-2.0; the drawing comes from the fixture corpus.
- The folder is not under `tests/fixtures/corpus/`, so this step does not change the protected kit.
- `organon corpus extraction-test` adds `tests/fixtures/formulas/formulas.pdf` to its fixtures and counts, per ingestor, the correct headings and the formula patterns found. With the extra installed, it runs both ingestors and writes the chosen one; a tie keeps `pdf`. This step commits the new `docs/analises/extraction-test-pdf.md` from a run with the extra, and sets `DEFAULT_PDF_INGESTOR` to its `chosen` value.

### 3.4 Must not change

The `pdf` plugin of S03C, the pipeline modules of S03B except the figure copy, the default dependencies of `pyproject.toml`, `tools/verify/`, `tests/fixtures/corpus/`.

## 4. Frameworks and libraries

| Package | Version | Where |
|---|---|---|
| docling | 2.156.0 | Extra `docling` only |
| matplotlib | 3.11.2 | Extra `dev` (fixture builder only) |
| pymupdf | 2.2 | Already installed (S03C) |

## 5. Files to create or change

```text
plugins/builtin/pdf-docling/...                 as §3.1
organon/corpus/pipeline.py                      figure file copy
organon/corpus/extraction_test.py               formula fixture and formula count
organon/corpus/ingestor_choice.py               DEFAULT_PDF_INGESTOR from the new report
organon/setup_models.py                         the docling entry
pyproject.toml                                  extra docling; matplotlib in dev
tools/fixtures/build_formulas.py
tests/fixtures/formulas/formulas.pdf  expected.json  LICENSES.md
docs/analises/extraction-test-pdf.md
tests/unit/plugins/docling/test_convert_mapping.py  test_extra_missing.py
tests/integration/test_docling_ingest.py        marked "docling": skipped when the extra is not installed
tests/integration/test_figures_api.py
```

## 6. Tests to write first

| Test | Proves |
|---|---|
| `test_extra_missing.py::test_import_error_gives_extra_not_installed` | With `docling` hidden from `sys.modules` import, the worker replies `extra_not_installed` and the message has `pip install -e ".[docling]"` |
| `test_convert_mapping.py::test_formula_item_becomes_latex_block` | A stub Docling document with a formula item gives a passage with `$$E = mc^2$$` |
| `test_convert_mapping.py::test_formula_without_latex_gives_warning` | A formula item with empty text gives a `formula_failed` warning with its page |
| `test_convert_mapping.py::test_picture_becomes_figure_line_in_its_leaf` | A picture on page 2 gives a `figure` line with the `unit_ref` of the page-2 leaf, its region and caption |
| `test_convert_mapping.py::test_table_item_becomes_markdown_table` | A table item gives a Markdown table with a header row |
| `test_figures_api.py::test_figure_file_is_served_and_listed_in_unit` | A stub ingestor with one figure: the file is under `files/figures/<source>/`, `get_unit` lists it, and its URL returns a PNG |
| `test_docling_ingest.py::test_formulas_pdf_gives_latex_and_figure` | With the extra: the fixture gives the patterns and the figure of `expected.json` |

## 7. VALs

Setup A (default install): [protocol §3](../verification-protocol.md#3-setup-from-a-clean-clone) with `STEP=S15A`, then `serve.sh start`, then:

```bash
api() { curl -sf -X POST -H 'content-type: application/json' -d "$2" "http://127.0.0.1:${PORT:-$ORGANON_PORT}/api/v1/$1"; }
export -f api
plan() {
cat > "$WORK/$1.json" <<JSON
{"steps": [
  {"op": "create_subject", "body": {"title": "Formulas $1", "language": "es"}, "save": {"subject": ".subject_id"}},
  {"op": "update_corpus_params", "body": {"subject_id": "\${subject}", "leaf_min_words": 1}},
  {"op": "add_source", "body": {"subject_id": "\${subject}", "file_path": "$PWD/tests/fixtures/formulas/formulas.pdf", "type": "pdf", "language": "es", "title": "Formulas" $2}, "save": {"source": ".source_id", "job": ".job_id"}},
  {"op": "get_job", "body": {"job_id": "\${job}"}, "until": ".state == \"done\" or .state == \"failed\"", "timeout_s": 1200, "save": {"state": ".state", "error_code": ".error.code", "error_message": ".error.message"}}
]}
JSON
}
plan forced ', "ingestor": "pdf-docling"'
plan default ''
run_val.sh VAL_DEV_S15A_0.1 -- "apiseq.py $WORK/forced.json --vars $EVIDENCE/forced.json"
run_val.sh VAL_DEV_S15A_0.2 -- "apiseq.py $WORK/default.json --vars $EVIDENCE/default.json"
```

Setup B (with the extra), after the VALs of setup A:

```bash
python3.12 -m venv "$WORK/venv-docling"
"$WORK/venv-docling/bin/pip" install --quiet -e "$WORK/repo[dev,docling]"
run_val.sh VAL_DEV_S15A_0.3 -- "ORGANON_HOME=$WORK/home-docling $WORK/venv-docling/bin/organon setup"
run_val.sh VAL_DEV_S15A_0.4 -- "ORGANON_HOME=$WORK/home-docling SERVE_CMD='$WORK/venv-docling/bin/organon serve --port 8796' HEALTH_URL=http://127.0.0.1:8796/api/v1/health serve.sh start"
plan docling ', "ingestor": "pdf-docling"'
jq '. + {"base": "http://127.0.0.1:8796/api/v1"}' "$WORK/docling.json" > "$WORK/d.json" && mv "$WORK/d.json" "$WORK/docling.json"
run_val.sh VAL_DEV_S15A_0.5 -- "apiseq.py $WORK/docling.json --vars $EVIDENCE/docling.json"
```

The plan of setup B runs against the server of the extra on port 8796. `VAL_DEV_S15A_0` is the setup; when it fails, every VAL of the step fails.

```gherkin
Scenario: VAL_DEV_S15A_1 Without the extra, the Docling ingestor fails with a typed error that names the install command
  # covers: SYS_STUDY_FormulaExtraction
  Given the default install, which has no Docling and no PyTorch
  When the agent adds the formula fixture with the ingestor pdf-docling
  Then the job fails with the code extra_not_installed
  And the message and the ingestion report name the command pip install -e ".[docling]"
```

```bash
run_val.sh VAL_DEV_S15A_1.1 -- "! python -c 'import docling' && ! python -c 'import torch'"
run_val.sh VAL_DEV_S15A_1.2 -- "jq -e '.state == \"failed\" and .error_code == \"extra_not_installed\" and (.error_message | contains(\"pip install -e \\\".[docling]\\\"\"))' $EVIDENCE/forced.json"
run_val.sh VAL_DEV_S15A_1.3 -- "S=\$(jq -r .subject $EVIDENCE/forced.json); R=\$(jq -r .source $EVIDENCE/forced.json); api get_ingest_report \"{\\\"subject_id\\\": \\\"\$S\\\", \\\"source_id\\\": \\\"\$R\\\"}\" | jq -e '.state == \"failed\" and .error.code == \"extra_not_installed\" and (.error.message | contains(\"[docling]\"))'"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S15A_2 Without the extra, a PDF without a forced ingestor uses the pdf ingestor
  # covers: SYS_STUDY_FormulaExtraction
  Given the default install
  When the agent adds the formula fixture without an ingestor
  Then the job ends done with the pdf ingestor
  And when the committed default is pdf-docling, the report has the warning default_ingestor_unavailable
```

```bash
run_val.sh VAL_DEV_S15A_2 -- "S=\$(jq -r .subject $EVIDENCE/default.json); R=\$(jq -r .source $EVIDENCE/default.json); D=\$(sed -n 's/^DEFAULT_PDF_INGESTOR = \"\\(.*\\)\"/\\1/p' organon/corpus/ingestor_choice.py); api get_ingest_report \"{\\\"subject_id\\\": \\\"\$S\\\", \\\"source_id\\\": \\\"\$R\\\"}\" | jq -e --arg d \"\$D\" '.state == \"done\" and .ingestor == \"pdf\" and (if \$d == \"pdf-docling\" then (.warnings | any(.code == \"default_ingestor_unavailable\")) else true end)'"
```

Pass condition: exit 0.

After VAL 2: `serve.sh stop`, then setup B.

```gherkin
Scenario: VAL_DEV_S15A_3 With the extra, formulas are kept as LaTeX
  # covers: SYS_STUDY_FormulaExtraction
  Given the install with the extra docling and its models
  When the formula fixture is ingested with pdf-docling
  Then the leaf titles equal the oracle file
  And at least 2 of the 3 formula patterns are in the passage text
  And the count of found patterns plus the count of formulas_failed is at least 3
```

```bash
export PORT=8796
run_val.sh VAL_DEV_S15A_3.1 -- "jq -e '.state == \"done\"' $EVIDENCE/docling.json"
run_val.sh VAL_DEV_S15A_3.2 -- "S=\$(jq -r .subject $EVIDENCE/docling.json); R=\$(jq -r .source $EVIDENCE/docling.json); api get_outline \"{\\\"subject_id\\\": \\\"\$S\\\", \\\"source_id\\\": \\\"\$R\\\"}\" > $EVIDENCE/outline_docling.json && jq -e --slurpfile e tests/fixtures/formulas/expected.json '[.. | objects | select(.is_leaf == true) | .title] == \$e[0].leaf_titles' $EVIDENCE/outline_docling.json"
run_val.sh VAL_DEV_S15A_3.3 -- "S=\$(jq -r .subject $EVIDENCE/docling.json); R=\$(jq -r .source $EVIDENCE/docling.json); for U in \$(jq -r '.. | objects | select(.is_leaf == true) | .unit_id' $EVIDENCE/outline_docling.json); do api get_unit \"{\\\"subject_id\\\": \\\"\$S\\\", \\\"unit_id\\\": \\\"\$U\\\", \\\"format\\\": \\\"text\\\"}\" | jq -r .text; done > $EVIDENCE/docling_text.md; F=\$(api get_ingest_report \"{\\\"subject_id\\\": \\\"\$S\\\", \\\"source_id\\\": \\\"\$R\\\"}\" | jq '.formulas_failed | length'); N=0; for p in \$(jq -r '.formula_patterns[]' tests/fixtures/formulas/expected.json); do grep -Eq -- \"\$p\" $EVIDENCE/docling_text.md && N=\$((N+1)); done; echo found=\$N failed=\$F; test \$N -ge 2 && test \$((N+F)) -ge 3"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S15A_4 With the extra, figures are image files linked to their units
  # covers: SYS_STUDY_UnitFigures
  Given the formula fixture is ingested with pdf-docling
  When the verifier reads the second leaf unit
  Then it lists a figure on page 2 with a region of four numbers and a caption with "Figura 1"
  And the figure URL returns a PNG file
  And the figure file is under files/figures of the source
```

```bash
run_val.sh VAL_DEV_S15A_4.1 -- "S=\$(jq -r .subject $EVIDENCE/docling.json); U=\$(jq -r '[.. | objects | select(.is_leaf == true and .title == \"2 Fracciones e integrales\")][0].unit_id' $EVIDENCE/outline_docling.json); api get_unit \"{\\\"subject_id\\\": \\\"\$S\\\", \\\"unit_id\\\": \\\"\$U\\\", \\\"format\\\": \\\"text\\\"}\" > $EVIDENCE/unit_fig.json && jq -e '[.figures[] | select((.caption | contains(\"Figura 1\")) and .page == 2 and (.region | length) == 4)] | length >= 1' $EVIDENCE/unit_fig.json"
run_val.sh VAL_DEV_S15A_4.2 -- "URL=\$(jq -r '[.figures[] | select(.caption | contains(\"Figura 1\"))][0].url' $EVIDENCE/unit_fig.json); curl -sf http://127.0.0.1:8796\$URL -o $EVIDENCE/figure.png && test \"\$(head -c 8 $EVIDENCE/figure.png | od -An -tx1 | tr -d ' \\n')\" = 89504e470d0a1a0a"
run_val.sh VAL_DEV_S15A_4.3 -- "S=\$(jq -r .subject $EVIDENCE/docling.json); R=\$(jq -r .source $EVIDENCE/docling.json); ls $WORK/home-docling/subjects/\$S/files/figures/\$R/*.png > /dev/null"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S15A_5 With the extra, the extraction test compares both PDF ingestors and the code keeps its choice
  # covers: SYS_STUDY_FormulaExtraction
  Given the install with the extra
  When the verifier runs the extraction test
  Then the result lists pdf and pdf-docling with their heading and formula counts
  And the chosen ingestor equals DEFAULT_PDF_INGESTOR and the committed report
```

```bash
run_val.sh VAL_DEV_S15A_5.1 -- "ORGANON_HOME=$WORK/home-docling $WORK/venv-docling/bin/organon corpus extraction-test --fixtures tests/fixtures/corpus --out $EVIDENCE/extraction.json && jq -e '([.ingestors[].id] | sort) == [\"pdf\", \"pdf-docling\"] and (.chosen == \"pdf\" or .chosen == \"pdf-docling\")' $EVIDENCE/extraction.json"
run_val.sh VAL_DEV_S15A_5.2 -- "C=\$(jq -r .chosen $EVIDENCE/extraction.json); grep -q \"DEFAULT_PDF_INGESTOR = \\\"\$C\\\"\" organon/corpus/ingestor_choice.py && grep -q 'pdf-docling' docs/analises/extraction-test-pdf.md"
```

Pass condition: each command exits 0. `VAL_DEV_S03C_5` command 2 is `limit: step-local` from this step on: command 2 here replaces it.

```gherkin
Scenario: VAL_DEV_S15A_6 The tests pass with and without the extra
  # covers: SYS_STUDY_FormulaExtraction, SYS_STUDY_UnitFigures
  Given both installs
  When the verifier runs pytest in each one
  Then no test fails, and the docling tests ran in the install with the extra
```

```bash
run_val.sh VAL_DEV_S15A_6.1 -- "python -m pytest -q tests testes"
run_val.sh VAL_DEV_S15A_6.2 -- "$WORK/venv-docling/bin/python -m pytest -q -m docling tests -rA | tee $EVIDENCE/pytest_docling.txt | grep -q 'PASSED.*test_formulas_pdf_gives_latex_and_figure'"
serve.sh stop
```

Pass condition: each command exits 0.

## 8. Out of scope

- Figures from EPUB and HTML sources.
- Showing figures in the Read section (S07D renders the figures that `get_unit` lists).
- Renderer plugins for fenced blocks (S15B).
- The FSRS optimizer extra (S11B).
