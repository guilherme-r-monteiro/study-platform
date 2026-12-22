# Verification protocol

Status: proposal for review. Date: 2026-12-06.

This protocol tells an independent verifier agent how to accept or reject one step of the [roadmap](README.md).
The verifier is not the implementer. It can be a low-budget agent. It needs no judgment: each VAL has commands and a pass condition.

## 1. Rules

1. **Trust no claim.** Do not read the notes, the PR text, the commit messages or the test names of the implementer as proof. Only the output of the commands in this protocol and in the step file is proof.
2. **Start from a clean clone.** Clone the repository into a new empty folder. Check out the head commit of the step branch. Do not reuse a virtual environment, a data home or a browser profile from an earlier run.
3. **Run every VAL of the step.** Run the VALs of the step file in their order.
4. **Run the regression set.** Then run every VAL of every step that the new step depends on, directly or through other steps, from their step files on the same commit. Section 6 gives the exception for VALs with a stated limit. The verifier runs this regression set once per step, before the merge, with `scope=full`; a red regression VAL blocks the merge.
5. **Record the evidence.** Keep the command output, the exit code and the screenshots of each VAL in the evidence folder (section 4).
6. **Fail on any red VAL.** One failed VAL fails the step. A VAL that cannot run (a missing tool, a crash of the setup) is a failed VAL, not a skipped VAL.
7. **Change nothing.** Do not edit the code, the tests or the fixtures to make a VAL pass. Report the failure.
8. **Check the protected files.** The verification kit and the fixture corpus belong to step F0. Run `git diff --stat <F0 merge commit> HEAD -- tools/verify tests/fixtures/corpus`. If a file changed and the step file does not say "changes the verification kit", the step fails with the VAL id `VAL_DEV_PROTECTED`.
9. **Run on a host that allows services.** The VALs start a server and a headless browser. Run them on a remote host or a CI runner, never on a computer that the protocol of the supervisor marks as a no-service host.

## 2. Tools to install on the verifier host

| Tool | Version | Use |
|---|---|---|
| Git | 2.40 or later | Clean clone |
| Python | 3.12 | The platform and the verification kit |
| Playwright for Python | 1.65.3 | Browser checks; installed by the setup commands below |
| Playwright browsers | The builds that Playwright 1.65.3 installs: Chromium and WebKit | Desktop and Pixel profiles (Chromium), iPhone profile (WebKit) |
| jq | 1.7 or later | Pass conditions on JSON responses (`jq -e`) |
| curl | 8.0 or later | API calls |
| ffmpeg | Not needed | Media checks use PyAV, which the platform installs |
| Disk | 6 GB free | Models (embeddings, whisper, speech) and browsers |

## 3. Setup from a clean clone

Run these commands at the start of each verification. `STEP` is the step id, for example `S03B`. `BRANCH` is the step branch.

```bash
set -euo pipefail
export STEP=S03B BRANCH=fm/organon-s03b
export WORK=$(mktemp -d)
export EVIDENCE=$WORK/evidence
mkdir -p "$EVIDENCE"
git clone --quiet https://github.com/guilherme-r-monteiro/study-platform.git "$WORK/repo"
git -C "$WORK/repo" checkout --quiet "$BRANCH"
git -C "$WORK/repo" rev-parse HEAD > "$EVIDENCE/commit.txt"
python3.12 -m venv "$WORK/venv"
. "$WORK/venv/bin/activate"
pip install --quiet -e "$WORK/repo[dev]"
python -m playwright install --with-deps chromium webkit
export ORGANON_HOME=$WORK/home ORGANON_PORT=8799 ORGANON_TEST_MODE=1
export PATH="$WORK/repo/tools/verify:$PATH"
cd "$WORK/repo"
```

Before step S01A merges, the package `organon` does not exist. For steps D0 and F0, install only the kit: `pip install --quiet playwright==1.65.3 jsonschema==4.26.0 av==16.0.1 pymupdf==2.2` and run `python -m playwright install --with-deps chromium webkit`.

Steps that need models (S04A, S05A, S08B, S09B and later) also run `organon setup` after the install. `organon setup` downloads the model files once into `$ORGANON_HOME/models` and checks their hashes.

### 3.1 Run the verification on GitHub Actions

The workflow `.github/workflows/verify.yml` is the runner of rule 9. It does the clean clone, the setup of section 3, the VALs of the step and of every step it depends on, the protected-file check and the report, on `ubuntu-latest` with a limit of 240 minutes for each job. `tools/verify/run_step.sh <STEP>` does the same on a host that you control.

The workflow runs one job per verified step, in parallel, then a `verify` job that merges the evidence (`merge_evidence.sh`) and writes the report. Each step job runs `run_step.sh <id>` with `SCOPE=step`: the setup of the dependency steps, then every VAL of the step. Setup mode runs every command of a dependency step, except that a `run_val.sh` call whose command contains `-m pytest ` or `browse.py --` is skipped. The other `run_val.sh` calls run without a record, so they do not count. In each job, an identical pytest command runs once (`pytest_cache.sh`), at the place of the first VAL that uses it, and gives its result to each VAL that uses it.

| Input `scope` | Jobs | Who uses it |
|---|---|---|
| `step` | The step | The builder, through the pull request run. This is the default, and the scope of each pull request run |
| `full` | The step and each dependency step (rule 4) | The independent verifier, once per step before the merge |

Each push to a pull request starts a `step` run. The builder reads that run and does not start its own run. `run_step.sh` on a host that you control reads `SCOPE` and defaults to `full`, which runs the step and the regression set in one process. A step VAL that needs data that only a pytest or browser check of an earlier step creates fails in `step` scope: create that data in a command of the earlier step that is not a pytest or browser check.

Start the run, wait for it and download the evidence:

```bash
gh workflow run verify.yml --repo guilherme-r-monteiro/study-platform -f step=<STEP> -f ref=<sha or branch> -f scope=full
sleep 5
run_id=$(gh run list --repo guilherme-r-monteiro/study-platform --workflow verify.yml --limit 1 --json databaseId --jq '.[0].databaseId')
gh run watch "$run_id" --repo guilherme-r-monteiro/study-platform --exit-status
gh run download "$run_id" --repo guilherme-r-monteiro/study-platform --name "verify-<STEP>-$run_id" --dir "$EVIDENCE"
```

Read the raw artifact: `report.md`, the folders `<VAL id>/` with `cmd.txt`, `out.txt` and `exit.txt`, the screenshots, `server.log`. Do not read the notes of the builder. A run that ends red, or a step of the run that cannot start, fails the step.

A pull request also starts the workflow, in `step` scope. It verifies the step in the branch name `fm/organon-<step>`; for any other branch it verifies F0 only. The VAL commands come from the step files (`tools/verify/extract_vals.py`): a `limit: chromium-only` or `limit: webkit-only` line before a block sets `VAL_PROFILES` for that block. A `limit: step-local` command is not skipped in the regression set; the step file text says how to handle it.

## 4. The verification kit

Step F0 builds the kit in `tools/verify/`. The kit is the only code that the verifier runs apart from the platform and its tests.

### 4.1 `run_val.sh`

```text
run_val.sh <VAL id> -- <command> [args...]
```

1. Makes the folder `$EVIDENCE/<VAL id>/`.
2. Writes the command to `cmd.txt`, runs it with `bash -o pipefail -c`, and writes the standard output and the standard error to `out.txt`.
3. Writes the exit code to `exit.txt`.
4. Adds one line to `$EVIDENCE/results.jsonl`: `{"val": "<VAL id>", "exit": <code>, "seconds": <n>, "at": "<ISO time>"}`.
5. Returns the exit code of the command.

A VAL with more than one command calls `run_val.sh` once per command, with the ids `<VAL id>.1`, `<VAL id>.2` and so on. The VAL passes when each of its commands returns 0.

### 4.2 `serve.sh`

```text
serve.sh start      starts the server in the background and waits for health
serve.sh stop       stops it and keeps its log
```

- The command is `$SERVE_CMD`, default `organon serve --port $ORGANON_PORT`.
- The health URL is `$HEALTH_URL`, default `http://127.0.0.1:$ORGANON_PORT/api/v1/health`.
- `start` fails with exit 1 when the health URL does not return status 200 within 60 s.
- The log is `$EVIDENCE/server.log`. The process id is `$WORK/server.pid`.

### 4.3 `apiseq.py`

```text
apiseq.py <plan.json> [--vars $EVIDENCE/vars.json]
```

Runs a list of API calls in order. Each call is `POST <base>/<op>` with a JSON body (section 8 of the [README](README.md#8-api-conventions-for-every-step)).

| Plan field | Meaning |
|---|---|
| `base` | Base URL; default `http://127.0.0.1:${ORGANON_PORT}/api/v1` |
| `steps[].op` | Operation name. A name that starts with `_test/` calls the test operations |
| `steps[].body` | JSON body. `${name}` is replaced with a saved variable or an environment variable |
| `steps[].expect_status` | Expected HTTP status; default 200 |
| `steps[].expect` | A jq expression that must give `true` on the response body |
| `steps[].save` | Map of variable name to a jq expression on the response body |
| `steps[].until` | A jq expression; the call repeats each second until it gives `true` |
| `steps[].timeout_s` | Limit for `until`; default 120 |

The tool stops at the first failed step, prints the step index, the response and the reason, and returns exit 1.
It merges the saved variables into the `--vars` file, so that later commands read them with `jq -r .<name> $EVIDENCE/vars.json`.

### 4.4 `browse.py`

```text
browse.py --val <VAL id> --profiles <list> [--fake-mic <wav>] --do <action> [--do <action> ...]
```

Runs the actions in order on each profile, each profile in a new browser context. It returns 0 only when every action passes on every profile.

| Profile | Browser | Device |
|---|---|---|
| `desktop` | Chromium | 1280 × 800, mouse |
| `phone360` | Chromium | 360 × 740, touch, mobile, device scale 3 |
| `pixel7` | Chromium | Playwright device "Pixel 7" |
| `iphone14` | WebKit | Playwright device "iPhone 14" |

The default `--profiles` is `desktop,phone360,pixel7,iphone14`.

| Action | Pass condition |
|---|---|
| `goto:<path>` | The page at `http://127.0.0.1:$ORGANON_PORT<path>` loads with status 200. A change of only the hash gets no response and also passes. A `file://` URL is also accepted |
| `click:<selector>` | The element exists and gets a click within 5 s. Selectors use the Playwright selector syntax |
| `tap:<selector>` | Same, with a touch tap. Only on touch profiles; on `desktop` it acts as `click` |
| `fill:<selector>=<text>` | The field takes the text |
| `press:<key>` | The key press is sent |
| `upload:<selector>=<file>` | The file input takes the file |
| `expect-visible:<selector>` | The element is visible within 5 s |
| `expect-visible-within:<selector>=<ms>` | The element is visible within `<ms>` milliseconds of the last `goto` |
| `expect-hidden:<selector>` | The element is hidden or absent within 5 s |
| `expect-text:<selector>=<text>` | The element text contains `<text>` within 5 s |
| `expect-count:<selector>=<n>` | Exactly `<n>` elements match within 5 s |
| `eval:<js>=<json>` | The JavaScript expression gives a value equal to the JSON value |
| `wait-ms:<n>` | Waits `<n>` milliseconds; always passes |
| `shot:<name>` | Saves `$EVIDENCE/<VAL id>/<name>-<profile>.png` (full page); always passes |
| `check:fits-width` | `document.documentElement.scrollWidth <= window.innerWidth` |
| `check:touch-targets` | On touch profiles: each visible `a`, `button`, `input`, `select`, `textarea`, `[role=button]` and `summary` has a box of at least 44 × 44 CSS pixels. On `desktop` it always passes |
| `check:axe` | axe-core 4.14.1, injected from `tools/verify/vendor/axe.min.js`, reports no violation with the impact `serious` or `critical` |
| `check:no-external` | No request of the context went to a host other than `127.0.0.1` since the context started |
| `check:console-clean` | No console message of the level `error` since the context started |
| `offline:on`, `offline:off` | Sets the network of the context off or on; always passes |
| `throttle:phone` | Chromium only: CPU slowdown 4 and network 1.6 Mbit/s down, 750 kbit/s up, 150 ms latency. On WebKit it is skipped and written to the log |
| `frame:<selector>` | Later actions act inside the frame that matches `<selector>`, until `frame:main` returns them to the page. Passes when the frame exists within 5 s |
| `api:<op>=<json>` | Calls the API from the test, not from the page, and saves the response as `last`; passes on status 200 |
| `expect-api:<jq>` | The jq expression gives `true` on `last` |

How an action splits its value: `eval:`, `expect-count:` and `expect-visible-within:` split at the last `=`. Every other action with a value splits at the first `=` that is not inside `[...]` or inside quotes, because selectors such as `[data-testid=x]` contain `=`. The `=` of the frame engine `internal:control=` is also not a split point.

`--fake-mic <wav>` starts Chromium with a fake microphone that plays the file. WebKit has no fake microphone, so a VAL with `--fake-mic` uses only Chromium profiles.

`browse.py` writes `$EVIDENCE/<VAL id>/browse.json` with each action, each profile, the result and the time.

### 4.5 `report.py`

```text
report.py > $EVIDENCE/report.md
```

Reads `results.jsonl` and writes the report of section 5.

## 5. Report format

The verifier writes one report per step run, with this exact structure. `report.py` writes sections 1 to 4; the verifier adds nothing else.

```markdown
# Verification report: <STEP>

| Field | Value |
|---|---|
| Step | <STEP> |
| Branch | <BRANCH> |
| Commit | <sha from commit.txt> |
| Date | <ISO time> |
| Host | <uname -a> |
| Result | PASS or FAIL |

## 1. Step VALs

| VAL | Commands | Result | Seconds | Evidence |
|---|---|---|---|---|
| VAL_DEV_<STEP>_1 | 3 | pass | 12 | VAL_DEV_<STEP>_1/ |

## 2. Regression VALs

(same table, for the VALs of the earlier steps)

## 3. Screenshots

(one line per PNG file: VAL, profile, file name)

## 4. Failures

(for each failed command: VAL id, command, exit code, the last 40 lines of out.txt)
```

The result is PASS only when sections 1 and 2 have no `fail` and section 4 is empty.
The verifier attaches `report.md` and a zip of the evidence folder to the PR as a comment, or gives their paths to its supervisor.

## 6. Regression scope and limits

| Case | Rule |
|---|---|
| Normal | Run the VALs of every earlier step in the dependency closure of the step (`scope=full`) |
| VAL that needs a model download | Run it. The models are in `$ORGANON_HOME/models` after `organon setup` |
| VAL marked `limit: chromium-only` | Run it on the Chromium profiles only; this is not a skip |
| VAL marked `limit: webkit-only` | Run it on the `iphone14` profile only. The Playwright build of Chromium has no AAC or H.264 decoder, and the fixture media use these codecs; this is not a skip |
| VAL marked `limit: step-local` | Run it only for its own step, not in the regression set, because a later step replaces the behavior on purpose. The step file names the later step |
| D0 VALs | Run them in the regression set of each UI step: the mockups must stay valid |

## 7. Test data

### 7.1 Fixture corpus

Step F0 commits the fixture corpus in `tests/fixtures/corpus/`. All texts and recordings are in the public domain. `tests/fixtures/corpus/LICENSES.md` names the origin of each file.

| File | Content | Origin |
|---|---|---|
| `es-quijote.md` | Chapters 1 to 3 of "Don Quijote de la Mancha", part 1, as Markdown with one `#` heading per chapter and `##` headings at fixed paragraph counts | Project Gutenberg eBook #2000, public domain |
| `es-quijote-toc.pdf` | The same text as a PDF of A5 pages with an embedded outline (one entry per chapter and per section) and printed page numbers | Built from `es-quijote.md` with PyMuPDF |
| `es-quijote-headings.pdf` | The same text without an outline, with bold numbered headings ("Capítulo 1", "1.1") | Same |
| `es-quijote-scanned.pdf` | Two pages: page 1 with a text layer, page 2 as an image without a text layer | Same |
| `es-quijote.epub` | The same text as an EPUB with one spine item per chapter | Built with EbookLib |
| `es-quijote.html` | Chapter 1 as one HTML page with `h1` and `h2` headings | Built from the Markdown |
| `es-quijote.pptx` | Three slides with a title and bullet text from chapter 1 | Built with python-pptx |
| `es-quijote-90s.m4a` | Seconds 0 to 90 of the LibriVox recording "Don Quijote, Volume 1", file `quijote_vol1_01_cervantes_64kb.mp3`, mono, AAC | LibriVox, public domain; source SHA-256 `a8ea0f202fad4fbcb41353d3ab334c9680b56474598c068b1cdac88d06a53cc4` |
| `es-quijote-20s.mp4` | Seconds 0 to 20 of the same recording with one still frame, H.264 and AAC | Built with PyAV |
| `es-recall-6s.wav` | Seconds 10 to 16 of the same recording, PCM 16 bit, 48 kHz, mono, for the fake microphone | Built with PyAV |
| `drawing.png` | A 600 × 400 drawing of three boxes and two arrows | Built with PyMuPDF |
| `MANIFEST.sha256` | The SHA-256 of each file above | `sha256sum` |
| `expected/*.json` | The expected unit trees and passage counts of each document fixture | Written by hand in F0 from the fixture text |

The builder is `tools/fixtures/build_corpus.py`. It downloads the two origin files once, checks the SHA-256 of the LibriVox file, and writes the files above. The committed files are the reference: the verifier checks them with `sha256sum -c tests/fixtures/corpus/MANIFEST.sha256` and never builds them again.

### 7.2 Known text for citations

The seeds and the VALs cite these exact strings of chapter 1. They are in the first paragraph of the chapter:

| Name | Text |
|---|---|
| `Q1` | `En un lugar de la Mancha` |
| `Q2` | `de cuyo nombre no quiero acordarme` |
| `Q3` | `no ha mucho tiempo que vivía un hidalgo` |
| `QBAD` | `En un lugar de la Castilla` |

### 7.3 Seeds

A seed is an `apiseq.py` plan that puts the platform in a known state through the public API. The verifier saves the JSON below to `$WORK/<seed>.json` and runs `apiseq.py $WORK/<seed>.json --vars $EVIDENCE/vars.json`. A seed can run only on a step at or after its minimum step.

**SEED_SUBJECT** (minimum S01A)

```json
{"steps": [
  {"op": "create_subject", "body": {"title": "Spanish", "language": "es"}, "save": {"subject": ".subject_id"}}
]}
```

**SEED_CORPUS** (minimum S03B; run after SEED_SUBJECT)

```json
{"steps": [
  {"op": "add_source", "body": {"subject_id": "${subject}", "file_path": "${PWD}/tests/fixtures/corpus/es-quijote.md", "type": "text", "language": "es", "title": "Don Quijote, capítulos 1 a 3"}, "save": {"source": ".source_id", "job": ".job_id"}},
  {"op": "get_job", "body": {"job_id": "${job}"}, "until": ".state == \"done\"", "timeout_s": 300},
  {"op": "get_outline", "body": {"subject_id": "${subject}", "source_id": "${source}"}, "expect": "[.. | objects | select(.is_leaf == true)] | length >= 3",
   "save": {"leaf1": "[.. | objects | select(.is_leaf == true)][0].unit_id", "leaf2": "[.. | objects | select(.is_leaf == true)][1].unit_id"}},
  {"op": "get_unit", "body": {"subject_id": "${subject}", "unit_id": "${leaf1}", "format": "passages"}, "save": {"p1": ".passages[0].passage_id"}},
  {"op": "get_unit", "body": {"subject_id": "${subject}", "unit_id": "${leaf2}", "format": "passages"}, "save": {"p2": ".passages[0].passage_id", "q2": ".passages[0].text[0:30]"}}
]}
```

**SEED_PATH** (minimum S06A; run after SEED_CORPUS)

```json
{"steps": [
  {"op": "put_path", "body": {"subject_id": "${subject}", "document": {
    "schema_version": 1, "id": "spanish-travel", "title": "Spanish", "goal": "travel",
    "time_target": {"valid_from": "2026-12-01", "minutes": {"mon": 30, "tue": 30, "wed": 30, "thu": 30, "fri": 30, "sat": 30, "sun": 30}},
    "units": ["${leaf1}", "${leaf2}"]}}, "save": {"path": ".path_id"}},
  {"op": "set_active_path", "body": {"subject_id": "${subject}", "path_id": "${path}"}}
]}
```

**SEED_ITEMS** (minimum S06B; run after SEED_PATH)

```json
{"steps": [
  {"op": "add_items", "body": {"subject_id": "${subject}", "path_id": "${path}", "items": [
    {"type": "flashcard@1", "unit_id": "${leaf1}", "body": {"front": "¿Dónde vivía el hidalgo?"}, "answer": {"back": "En un lugar de la Mancha"}, "citations": [{"passage_id": "${p1}", "quote": "En un lugar de la Mancha"}]},
    {"type": "flashcard@1", "unit_id": "${leaf1}", "body": {"front": "¿Qué no quiere recordar el narrador?"}, "answer": {"back": "El nombre del lugar"}, "citations": [{"passage_id": "${p1}", "quote": "de cuyo nombre no quiero acordarme"}]},
    {"type": "choice@1", "unit_id": "${leaf1}", "body": {"prompt": "¿Cuándo vivía el hidalgo?", "options": ["Hace mucho tiempo", "No hace mucho tiempo", "En el futuro"]}, "answer": {"correct": [1]}, "citations": [{"passage_id": "${p1}", "quote": "no ha mucho tiempo que vivía un hidalgo"}]},
    {"type": "typed-answer@1", "unit_id": "${leaf1}", "body": {"prompt": "Complete: En un lugar de la ..."}, "answer": {"accepted": ["Mancha"]}, "citations": [{"passage_id": "${p1}", "quote": "En un lugar de la Mancha"}]},
    {"type": "flashcard@1", "unit_id": "${leaf2}", "body": {"front": "Primeras palabras del capítulo 2"}, "answer": {"back": "${q2}"}, "citations": [{"passage_id": "${p2}", "quote": "${q2}"}]}
  ]}, "save": {"item1": ".item_ids[0]", "item3": ".item_ids[2]", "item4": ".item_ids[3]"}}
]}
```

**SEED_SESSION** (minimum S07B; run after SEED_ITEMS)

```json
{"steps": [
  {"op": "_test/clock", "body": {"now": "2026-12-07T08:00:00-03:00"}},
  {"op": "_test/prebuild", "body": {"subject_id": "${subject}", "path_id": "${path}"}, "expect": ".prepared_ids | length == 2"}
]}
```

Later steps define their own seeds in their step files, with the same format, and name the shared seeds that they need first.

## 8. Test operations

When `ORGANON_TEST_MODE=1`, the server adds operations under `/api/v1/_test/`. Without it, these routes return 404 and are not in the OpenAPI description. Step S01A has a VAL for this.

| Operation | Step | Input | Effect |
|---|---|---|---|
| `_test/clock` | S01A | `{"now": "<ISO time>"}` | Sets the clock of the server; every service reads time from it |
| `_test/clock_reset` | S01A | `{}` | Returns to the real clock |
| `_test/create_path_row` | S02D | `{"subject_id", "path_id", "title"}` | Inserts a bare `path` row, for plugin VALs before S06A |
| `_test/prebuild` | S07B | `{"subject_id", "path_id"}` | Runs the session builder at once and returns `{"prepared_ids"}` |
| `_test/run_jobs` | S01A | `{}` | Runs each queued job to its end before it returns |
| `GET /_test/harness?dir=<folder>&fixture=<file>&mode=frame or run or feedback` | S02C (S02E and S13A add `answer` and `mode=run`) | Query string | Opens a plugin folder in the real frame host. `harness-status` and `harness-output` show the state and the last message of the frame |
| `GET /_test/render.html` | S15B | Query string | Renders a Markdown fixture with the registered renderer plugins |

`add_source` accepts `http://127.0.0.1` URLs only in test mode (S03A), so the verifier can serve fixture files from the verifier host.

No step may add a test operation that writes a row that the public API cannot write, except `_test/create_path_row`.
