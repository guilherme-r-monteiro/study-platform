# F0: Verification kit and fixture corpus

Wave 0. Model class: low-budget implementer. Size: M. Slice: none (it serves every slice).

## 1. Goal

Build the tools that the independent verifier runs (`tools/verify/`) and the fixture corpus that every VAL uses (`tests/fixtures/corpus/`).
After this step, a verifier can run any VAL of any later step with the commands of the [verification protocol](../verification-protocol.md).

- System requirements delivered: none. This step is the test base for all of them.
- Acceptance scenarios moved forward: none directly; every `VAL_STUDY_` scenario uses the fixture corpus.

## 2. Depends on

Nothing. It can run at the same time as D0.

## 3. Architecture slice

### 3.1 Components

None of the platform. The kit is test tooling. It never imports the `organon` package, so it works before S01A.

### 3.2 Interfaces it must expose

The command lines, options, actions and outputs of [verification-protocol.md §4](../verification-protocol.md#4-the-verification-kit), exactly:

| Tool | Interface |
|---|---|
| `tools/verify/run_val.sh` | §4.1: arguments, files `cmd.txt`, `out.txt`, `exit.txt`, the line of `results.jsonl`, exit code |
| `tools/verify/serve.sh` | §4.2: `start`, `stop`, `SERVE_CMD`, `HEALTH_URL`, 60 s limit, `server.log`, `server.pid` |
| `tools/verify/apiseq.py` | §4.3: plan fields, `${name}` substitution from saved variables then from the environment, `--vars` merge, exit codes |
| `tools/verify/browse.py` | §4.4: profiles, every action, `--fake-mic`, `browse.json`, screenshots |
| `tools/verify/report.py` | §5: the report format |
| `tools/fixtures/build_corpus.py` | §7.1: builds the fixture files from the two origin files |

`apiseq.py` evaluates jq expressions with the `jq` program (`jq -e` for `expect` and `until`, `jq -c` for `save`). It does not use a Python jq library.
`browse.py` uses the synchronous Playwright API. It records each request URL of the context for `check:no-external`, and each console message for `check:console-clean`.

### 3.3 Fixture corpus

The files and their content are in [verification-protocol.md §7.1](../verification-protocol.md#71-fixture-corpus). Extra rules:

| File | Rule |
|---|---|
| `es-quijote.md` | Text of chapters 1, 2 and 3 of part 1 from Project Gutenberg eBook #2000 (`https://www.gutenberg.org/cache/epub/2000/pg2000.txt`), without the Gutenberg header and footer. One `# Capítulo N` heading per chapter. A `## N.M` heading before paragraph 1, 6 and 11 of each chapter (fewer when the chapter has fewer paragraphs) |
| `es-quijote-toc.pdf` | A5, 11 pt, printed page number at the bottom of each page, page labels equal to the numbers. Outline: level 1 per chapter, level 2 per section |
| `es-quijote-headings.pdf` | Same pages, no outline. Chapter headings 16 pt bold, section headings 13 pt bold, body 11 pt regular |
| `es-quijote-scanned.pdf` | Page 1: the first page of `es-quijote-toc.pdf`. Page 2: the second page rendered at 200 dpi and inserted as an image only |
| `es-quijote.epub` | EPUB 3, language `es`, one spine item per chapter, navigation document with the chapters |
| `es-quijote.html` | Chapter 1: `h1` for the chapter, `h2` per section, `p` per paragraph, `lang="es"` |
| `es-quijote.pptx` | Slide 1 title "Capítulo 1", slides 2 and 3 titled "1.1" and "1.2" with the first sentence of each paragraph as bullets |
| `es-quijote-90s.m4a` | Trim 0 s to 90 s of the LibriVox file, mono, 64 kbit/s AAC in M4A |
| `es-quijote-20s.mp4` | 640 × 360, one still frame that shows the text "Don Quijote" (render with PyMuPDF to PNG, then encode), 1 frame per second, H.264, plus the audio of 0 s to 20 s |
| `es-recall-6s.wav` | Audio of 10 s to 16 s, PCM s16le, 48 kHz, mono |
| `expected/es-quijote-md.json` | `{"leaf_titles": [...], "leaf_count": n, "parents": {"<leaf title>": "<parent title>"}}` for the Markdown file |
| `expected/es-quijote-toc-pdf.json` | Same keys, plus `"leaf_first_page": {"<leaf title>": n}` |
| `expected/es-quijote-headings-pdf.json` | Same keys as the TOC file |
| `expected/es-quijote-epub.json`, `expected/es-quijote-html.json`, `expected/es-quijote-pptx.json` | Same keys as the Markdown file |
| `LICENSES.md` | Per file: origin URL, author, license (public domain), the build command |
| `MANIFEST.sha256` | `sha256sum` output for every file in the folder except itself, sorted by name |

The expected files hold the structure of the fixture as the author of the fixture knows it. They are the oracle of the ingestor VALs of S03B, S03C, S03D and S15A.

### 3.4 Must not change

- Any file outside `tools/verify/`, `tools/fixtures/`, `tests/fixtures/corpus/` and `pyproject.toml`-free install notes. F0 does not create `pyproject.toml`; S01A does.
- `testes/`, `pscpp/`, `painel/`, `scripts/`, `requirements.txt`.

## 4. Frameworks and libraries

| Package | Version | Use |
|---|---|---|
| Python | 3.12 | All tools |
| playwright | 1.65.3 | `browse.py` |
| pymupdf | 2.2 | PDF and PNG fixtures |
| av | 16.0.1 | Audio and video fixtures and duration checks |
| ebooklib | 0.21 | EPUB fixture |
| python-pptx | 1.0.2 | PPTX fixture |
| axe-core | 4.14.1 (`tools/verify/vendor/axe.min.js`, with its MPL-2.0 license file) | `check:axe` |
| jq | 1.7 or later (system program) | `apiseq.py` |

`tools/verify/requirements.txt` lists the Python packages with these pins, so that the verifier can install the kit alone.

## 5. Files to create

```text
tools/verify/
  README.md                 how to run each tool; points to the protocol
  requirements.txt
  run_val.sh
  serve.sh
  apiseq.py
  browse.py
  report.py
  vendor/axe.min.js
  vendor/axe-core-LICENSE.txt
tools/fixtures/
  build_corpus.py
tests/fixtures/corpus/
  es-quijote.md  es-quijote-toc.pdf  es-quijote-headings.pdf  es-quijote-scanned.pdf
  es-quijote.epub  es-quijote.html  es-quijote.pptx
  es-quijote-90s.m4a  es-quijote-20s.mp4  es-recall-6s.wav  drawing.png
  expected/*.json
  LICENSES.md  MANIFEST.sha256
tests/verify_kit/
  test_apiseq.py  test_browse.py  test_run_val.py  test_report.py
  site/index.html  site/wide.html  site/small-target.html  site/external.html
```

## 6. Tests to write first

| Test | Proves |
|---|---|
| `test_run_val.py::test_records_exit_code_and_output` | `run_val.sh` writes the four files and one `results.jsonl` line; it returns the exit code of the command |
| `test_run_val.py::test_pipe_failure_is_a_failure` | `false \| true` gives exit 1 (pipefail) |
| `test_apiseq.py::test_substitutes_saved_and_environment_variables` | Against a stub HTTP server in the test, `${a}` from a saved value and `${HOME}` from the environment are replaced |
| `test_apiseq.py::test_until_repeats_until_true` | A stub that gives `running` twice, then `done`, passes |
| `test_apiseq.py::test_stops_at_first_failed_expect` | Exit 1 and the index of the failed step in the output |
| `test_browse.py::test_fits_width_fails_on_wide_page` | `site/wide.html` (a 600 px wide `div`) fails `check:fits-width` on `phone360` |
| `test_browse.py::test_touch_targets_fail_on_small_button` | `site/small-target.html` (a 20 px button) fails on `pixel7` and passes on `desktop` |
| `test_browse.py::test_no_external_fails_on_external_request` | `site/external.html` (an image from `https://example.org`) fails `check:no-external` |
| `test_browse.py::test_axe_passes_on_clean_page` | `site/index.html` passes `check:axe` on all four profiles |
| `test_browse.py::test_shot_writes_one_file_per_profile` | Four PNG files with the profile names |
| `test_report.py::test_fail_line_makes_fail_result` | One `exit != 0` line gives `Result | FAIL` and a section 4 entry |

The browser tests serve `tests/verify_kit/site/` with a `http.server` thread inside the test process on a free port.

## 7. VALs

Setup: the D0/F0 setup of [protocol §3](../verification-protocol.md#3-setup-from-a-clean-clone), plus `pip install --quiet -r tools/verify/requirements.txt ebooklib==0.21 python-pptx==1.0.2 pytest==9.2.0`.

```gherkin
Scenario: VAL_DEV_F0_1 The fixture corpus is complete and unchanged
  # covers: none (test base)
  Given a clean clone of the step branch
  When the verifier checks the manifest
  Then every file in the manifest has its hash
```

```bash
run_val.sh VAL_DEV_F0_1 -- "cd tests/fixtures/corpus && sha256sum --strict -c MANIFEST.sha256 && test \$(wc -l < MANIFEST.sha256) -ge 18"
```

Pass condition: exit 0.

```gherkin
Scenario: VAL_DEV_F0_2 The fixture files have the stated properties
  # covers: none (test base)
  Given the fixture corpus
  When the verifier reads each file with PyMuPDF and PyAV
  Then each property of protocol §7.1 holds
```

```bash
run_val.sh VAL_DEV_F0_2 -- python - <<'PY'
import av, pymupdf
d = "tests/fixtures/corpus/"
toc = pymupdf.open(d + "es-quijote-toc.pdf")
assert len(toc.get_toc()) >= 6, "outline"
assert len(pymupdf.open(d + "es-quijote-headings.pdf").get_toc()) == 0, "no outline"
scan = pymupdf.open(d + "es-quijote-scanned.pdf")
assert len(scan) == 2 and len(scan[0].get_text()) > 200 and len(scan[1].get_text().strip()) == 0, "scanned"
assert "En un lugar de la Mancha" in open(d + "es-quijote.md", encoding="utf-8").read(), "Q1"
for name, low, high in [("es-quijote-90s.m4a", 89.5, 90.5), ("es-quijote-20s.mp4", 19.5, 20.5), ("es-recall-6s.wav", 5.9, 6.1)]:
    c = av.open(d + name)
    s = c.duration / 1_000_000
    assert low <= s <= high, (name, s)
print("ok")
PY
```

Pass condition: exit 0 and the last line of `out.txt` is `ok`.

```gherkin
Scenario: VAL_DEV_F0_3 The kit tests pass
  # covers: none (test base)
  Given the kit is installed
  When the verifier runs the kit tests
  Then every test passes
```

```bash
run_val.sh VAL_DEV_F0_3 -- "python -m pytest -q tests/verify_kit"
```

Pass condition: exit 0 and `out.txt` has no `failed` and no `error`.

```gherkin
Scenario: VAL_DEV_F0_4 browse.py works on all four profiles with evidence
  # covers: none (test base)
  Given a static page served on the verifier host
  When the verifier runs browse.py on it
  Then each action passes on each profile and four screenshots exist
```

```bash
python -m http.server 8799 --bind 127.0.0.1 --directory tests/verify_kit/site > "$EVIDENCE/http.log" 2>&1 & echo $! > "$WORK/http.pid"
sleep 1
run_val.sh VAL_DEV_F0_4.1 -- "browse.py --val VAL_DEV_F0_4 --do goto:/index.html --do check:fits-width --do check:touch-targets --do check:axe --do check:no-external --do check:console-clean --do shot:index"
run_val.sh VAL_DEV_F0_4.2 -- "test \$(ls \$EVIDENCE/VAL_DEV_F0_4/index-*.png | wc -l) -eq 4"
run_val.sh VAL_DEV_F0_4.3 -- "! browse.py --val VAL_DEV_F0_4_neg --profiles phone360 --do goto:/wide.html --do check:fits-width"
kill "$(cat "$WORK/http.pid")"
```

Pass condition: each of the three commands exits 0. Command 3 proves that a failed check gives a non-zero exit.

```gherkin
Scenario: VAL_DEV_F0_5 serve.sh and apiseq.py work against a stub server
  # covers: none (test base)
  Given a stub command that serves a health file
  When the verifier starts it with serve.sh and runs a plan
  Then the plan saves a variable and serve.sh stops the stub
```

```bash
mkdir -p "$WORK/stub/api/v1" && echo '{"status": "ok"}' > "$WORK/stub/api/v1/health"
export SERVE_CMD="python -m http.server 8799 --bind 127.0.0.1 --directory $WORK/stub"
run_val.sh VAL_DEV_F0_5.1 -- "serve.sh start"
printf '%s' '{"base": "http://127.0.0.1:8799/api/v1", "steps": []}' > "$WORK/empty.json"
run_val.sh VAL_DEV_F0_5.2 -- "apiseq.py $WORK/empty.json --vars $EVIDENCE/vars.json"
run_val.sh VAL_DEV_F0_5.3 -- "serve.sh stop && ! curl -sf http://127.0.0.1:8799/api/v1/health"
unset SERVE_CMD
```

Pass condition: each command exits 0.

## 8. Out of scope

- Any platform code. S01A adds the `organon` package and the `[dev]` extra that the protocol setup installs.
- Seeds. They are data in the protocol and in the step files.
- The formula fixture `formulas.pdf`, which S15A adds with its own builder.
