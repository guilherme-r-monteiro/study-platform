# S03E: Corpus section

Wave 5. Model class: low-budget implementer (one list view and one tree view). Size: S. Slice: 3.

## 1. Goal

Fill the Corpus section (`#/corpus`): the sources of the active subject, each with its origin, and the unit tree of each source.
After this step the learner sees what the agent collected, also without an agent.

- System requirements delivered: `SYS_STUDY_CorpusView`.
- Acceptance scenarios moved forward: `VAL_STUDY_SetUpPathWithAgent` ("the corpus page lists the sources, each with its origin; each source shows its units").

## 2. Depends on

| Step | What it gives |
|---|---|
| S03B | `get_outline` (unit trees) and ingest of text sources |
| S01B | The app shell, `sections/corpus.js`, `api.js`, `state.js` (`activeContext`) |

`list_sources` comes from S03A through S03B.

## 3. Architecture slice

Component: `CMP_SetupViews`. Read first: [web-interface.md §2](../../architecture/web-interface.md#2-sections) row "Corpus", the D0 mockup `docs/design/screens/corpus.html`, the [README §8.1](../README.md#81-interface-ledger) rows `list_sources` and `get_outline`.

### 3.1 View

`organon/web/static/js/sections/corpus.js`, `render(main, params)`:

1. Calls `activeContext()`. With no subject, it shows the empty state `data-testid="empty-corpus"` with the text "No subject yet. Ask the agent to add sources."
2. Calls `list_sources` for the subject (all pages, `limit` 100), then `get_outline` once per source.
3. One `section` per source, `data-testid="source"`, `data-source-id="<source_id>"`, with:
   - the title (`h2`), the type and the language;
   - the origin: `data-testid="source-origin"` with the URL as a link (`rel="noopener"`, only `https:` and `http:` URLs become links) or the original path as text, the date of entry (local date), the first 12 characters of the SHA-256 with the full value in `title`, the size in KB or MB, the license note when it exists;
   - the ingest state `data-testid="ingest-state"`;
   - the unit tree: nested `details`/`summary` for units with children; a leaf is a list item `data-testid="unit-leaf"` with the title, the minutes, and links to `#/read/<unit_id>` and, for media units (locator with `start_s`), `#/watch/<unit_id>`.
4. Text from the API is set with `textContent`, never `innerHTML`.
5. Long titles wrap; the tree indents by `var(--space-3)` per level, at most 6 levels on the phone, then no more indent; so the page fits 360 pixels.

### 3.2 Must not change

The operations and the server, `organon/web/static/js/{api,state,router,nav,main}.js`, `css/tokens.css`, other section modules, `pscpp/`, `testes/`, `tools/verify/`, `tests/fixtures/corpus/`.

## 4. Frameworks and libraries

No new package or library. Tests use pytest 9.2.0 and Playwright 1.65.3.

## 5. Files to create or change

```text
organon/web/static/js/sections/corpus.js
organon/web/static/css/app.css          styles of the source card and the tree, from the design
tests/e2e/test_corpus_section.py
```

## 6. Tests to write first

| Test | Proves |
|---|---|
| `test_corpus_section.py::test_empty_state_without_subject` | An empty home shows `empty-corpus` |
| `test_corpus_section.py::test_source_with_origin_and_tree` | After a text source ingest, one `source` with its path, date, hash and as many `unit-leaf` as leaf units in `get_outline` |
| `test_corpus_section.py::test_url_origin_is_a_link` | A source added by URL shows an `a` with that `href` |
| `test_corpus_section.py::test_text_is_not_html` | A title `<b>x</b>` shows as text, with no `b` element |
| `test_corpus_section.py::test_fits_360_with_deep_tree` | A 7-level outline fits 360 pixels |

## 7. VALs

Setup: [protocol §3](../verification-protocol.md#3-setup-from-a-clean-clone) with `STEP=S03E`.
The Corpus section shows the active subject, so these VALs run on a server with an empty data home.
The seed is SEED_SUBJECT and SEED_CORPUS of [protocol §7.3](../verification-protocol.md#73-seeds) with `leaf_min_words` 50, because the fixture oracle counts the leaves at that size (as in S03B):

```bash
serve.sh stop
export MAIN_HOME=$ORGANON_HOME ORGANON_HOME=$WORK/home-s03e
serve.sh start
cat > "$WORK/seed_s03e.json" <<'JSON'
{"steps": [
  {"op": "create_subject", "body": {"title": "Spanish", "language": "es"}, "save": {"subject": ".subject_id"}},
  {"op": "update_corpus_params", "body": {"subject_id": "${subject}", "leaf_min_words": 50}},
  {"op": "add_source", "body": {"subject_id": "${subject}", "file_path": "${PWD}/tests/fixtures/corpus/es-quijote.md", "type": "text", "language": "es", "title": "Don Quijote, capítulos 1 a 3"}, "save": {"source": ".source_id", "job": ".job_id"}},
  {"op": "get_job", "body": {"job_id": "${job}"}, "until": ".state == \"done\"", "timeout_s": 300}
]}
JSON
apiseq.py "$WORK/seed_s03e.json" --vars "$EVIDENCE/vars.json"
export LEAVES=$(jq .leaf_count tests/fixtures/corpus/expected/es-quijote-md.json)
```

```gherkin
Scenario: VAL_DEV_S03E_1 The corpus page lists each source with its origin and its units
  # covers: SYS_STUDY_CorpusView
  Given a subject with the Markdown fixture source
  When the learner opens the Corpus section on each profile
  Then the page shows one source with its path, its date and its hash, and one leaf per leaf unit of the fixture
```

```bash
run_val.sh VAL_DEV_S03E_1 -- "browse.py --val VAL_DEV_S03E_1 --do goto:/#/corpus --do expect-count:[data-testid=source]=1 --do expect-text:[data-testid=source-origin]=es-quijote.md --do expect-text:[data-testid=source-origin]=\$(sha256sum tests/fixtures/corpus/es-quijote.md | cut -c1-12) --do expect-count:[data-testid=unit-leaf]=$LEAVES --do expect-text:[data-testid=ingest-state]=done --do check:fits-width --do check:touch-targets --do check:axe --do check:no-external --do check:console-clean --do shot:corpus"
```

Pass condition: exit 0. `$LEAVES` comes from the fixture oracle, not from the platform.

```gherkin
Scenario: VAL_DEV_S03E_2 The learner opens a unit from the tree with touch
  # covers: SYS_STUDY_CorpusView
  Given the corpus page on a phone
  When the learner taps the first chapter and then the read link of its first leaf
  Then the Read section opens for that unit
```

```bash
run_val.sh VAL_DEV_S03E_2 -- "browse.py --val VAL_DEV_S03E_2 --profiles phone360,pixel7,iphone14 --do goto:/#/corpus --do 'tap:[data-testid=source] summary >> nth=0' --do 'tap:[data-testid=unit-leaf] a[href^=\"#/read/\"] >> nth=0' --do expect-visible:main[data-section=read] --do shot:open-unit"
```

Pass condition: exit 0.

```gherkin
Scenario: VAL_DEV_S03E_3 A second source by URL shows its URL as the origin
  # covers: SYS_STUDY_CorpusView
  Given a local file server in test mode
  When the agent adds the HTML fixture by URL
  Then the corpus page lists two sources and the new one links to its URL
```

```bash
python -m http.server 8797 --bind 127.0.0.1 --directory tests/fixtures/corpus > "$EVIDENCE/files.log" 2>&1 & echo $! > "$WORK/files.pid"
S=$(jq -r .subject $EVIDENCE/vars.json)
cat > $WORK/add_url.json <<EOF
{"steps": [
  {"op": "add_source", "body": {"subject_id": "$S", "url": "http://127.0.0.1:8797/es-quijote.md", "type": "text", "language": "es", "title": "Quijote por URL"}, "save": {"job_dup": ".job_id"}},
  {"op": "get_job", "body": {"job_id": "\${job_dup}"}, "until": ".state == \"done\""},
  {"op": "get_job", "body": {"job_id": "\${job_dup}"}, "expect": ".result.duplicate == true and .result.source_id == \"\${source}\""},
  {"op": "add_source", "body": {"subject_id": "$S", "url": "http://127.0.0.1:8797/es-quijote.html", "type": "web", "language": "es", "title": "Quijote HTML"}, "save": {"job_html": ".job_id"}},
  {"op": "get_job", "body": {"job_id": "\${job_html}"}, "until": ".state == \"done\" or .state == \"failed\""}
]}
EOF
run_val.sh VAL_DEV_S03E_3.1 -- "apiseq.py $WORK/add_url.json --vars $EVIDENCE/vars.json"
run_val.sh VAL_DEV_S03E_3.2 -- "browse.py --val VAL_DEV_S03E_3 --profiles desktop,phone360 --do goto:/#/corpus --do expect-count:[data-testid=source]=2 --do 'expect-count:[data-testid=source-origin] a[href=\"http://127.0.0.1:8797/es-quijote.html\"]=1' --do check:fits-width --do shot:two-sources"
kill "$(cat "$WORK/files.pid")"
```

Pass condition: each command exits 0. The first `add_source` and its job result prove that the same bytes by URL give the existing source. The HTML source may end `failed` when no HTML ingestor is installed yet (S03D); the page still lists it with its origin and its ingest state.

```gherkin
Scenario: VAL_DEV_S03E_4 The tests of the step pass
  # covers: SYS_STUDY_CorpusView
  Given the clean clone
  When the verifier runs pytest
  Then no test fails
```

```bash
run_val.sh VAL_DEV_S03E_4 -- "python -m pytest -q tests testes"
```

Pass condition: exit 0.

After the last VAL, start the server again on the first data home, for the steps that follow:

```bash
serve.sh stop
export ORGANON_HOME=$MAIN_HOME
serve.sh start
```

## 8. Out of scope

- Structure edits from the web interface (the agent edits through `edit_structure`).
- The Read section (S07D) and the Watch section (S04B); this step only links to them.
- Unit cards in the tree (`with_cards`), which S05B adds to the outline.
