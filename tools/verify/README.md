# Verification kit

Tools that an independent verifier runs to accept or reject a roadmap step.
The full rules are in `docs/roadmap/verification-protocol.md` (section 4 for the tools, section 5 for the report, section 7.1 for the fixtures).
The kit never imports the `organon` package.

## Install

```bash
python3.12 -m venv "$WORK/venv" && . "$WORK/venv/bin/activate"
pip install --quiet -r tools/verify/requirements.txt ebooklib==0.21 python-pptx==1.0.2 pytest==9.2.0
python -m playwright install --with-deps chromium webkit
export PATH="$PWD/tools/verify:$PATH"
```

`jq` 1.7 or later and `curl` must be on the system.
Set `EVIDENCE` (evidence folder), `WORK` (scratch folder), `STEP`, `BRANCH` and `ORGANON_PORT` as in protocol section 3.

## Tools

| Tool | Use |
|---|---|
| `run_val.sh <VAL id> -- <command>` | Runs one command, writes `cmd.txt`, `out.txt`, `exit.txt` under `$EVIDENCE/<VAL id>/` and one line in `$EVIDENCE/results.jsonl`. Returns the exit code of the command. `pipefail` is on. One argument after `--` is a shell string; several arguments run as one command and keep standard input. Exit 2 means a usage error |
| `serve.sh start` or `stop` | Starts `$SERVE_CMD` (default `organon serve --port $ORGANON_PORT`) in the background and waits up to 60 s for status 200 at `$HEALTH_URL` (default `http://127.0.0.1:$ORGANON_PORT/api/v1/health`). Log: `$EVIDENCE/server.log`; each start appends to it. Process id: `$WORK/server.pid` |
| `apiseq.py <plan.json> [--vars file]` | Runs the API calls of a plan. `--vars` defaults to `$EVIDENCE/vars.json`; saved variables are merged into it. Exit 0 pass, 1 failed step (output names `steps[i]`), 2 bad plan |
| `browse.py --val <id> [--profiles list] [--fake-mic wav] --do <action> ...` | Runs browser actions on the profiles `desktop`, `phone360`, `pixel7`, `iphone14`. Writes `$EVIDENCE/<id>/browse.json` and screenshots. Exit 0 only when every action passes on every profile |
| `run_step.sh <STEP>` | Runs the VALs of the step and of its dependency steps in dependency order, then the protected-file check and `report.py`. `SCOPE` sets the scope (see below) |
| `extract_vals.py <STEP> --order`, `--script` or `--setup` | Prints the dependency order, the setup and the bash blocks of section 7 of the step file as a script, or the same script in setup mode (see below) |
| `pytest_cache.sh <command>` | Runs a pytest command once per `$WORK`. A second call with the same command text waits for the first and gives the same output and exit code. `run_val.sh` uses it for each command that contains `-m pytest `. The command runs at the place of its VAL, not beside other VALs, so timing tests do not share the host with them. It does not get `ORGANON_LEGACY_DB` or `PSCPP_DB` from the VAL script |
| `merge_evidence.sh <parts> <run id> <STEP>...` | Merges the evidence folders `part-<STEP>-<run id>` of the parallel jobs into `$EVIDENCE`: `results.jsonl`, the VAL folders, and the other files under `jobs/<STEP>/`. A step without results gets the failed record `VAL_JOB_<STEP>` |
| `report.py > $EVIDENCE/report.md` | Writes the verification report from `results.jsonl`. The result is FAIL when any command failed, or when no command ran |

## Scope of a run

The rule for a dependency step in `step` scope: every command of its section 7 bash blocks runs, because many seeds run inside `run_val.sh` calls. A `run_val.sh` call whose command contains `-m pytest ` or `browse.py --` is skipped. Any other `run_val.sh` call runs its command without a record in `results.jsonl`; its output goes to `$EVIDENCE/setup.log`.

| `SCOPE` | Dependency steps | The step itself | Who uses it |
|---|---|---|---|
| `full` (default of `run_step.sh`) | Every VAL, recorded (regression set) | Every VAL | A verifier on its own host |
| `step` | Setup mode: no record, no pytest, no browser | Every VAL | Each job of `verify.yml` |

`verify.yml` runs one job per verified step, each with `SCOPE=step`, then a `verify` job that merges the evidence and writes the report. Scope `step` verifies the step only; scope `full` also verifies each dependency step in its own parallel job.

Both modes also run the setup that section 7 writes as text:

- When the text before the first fence names `serve.sh start` and no bash line before the first `run_val.sh` line starts the server, the script runs `serve.sh stop`, then `serve.sh start`, first.
- A line of that text that starts with `Setup:`, `Save SEED_` or `Run SEED_` names seeds. The script writes and runs each one in the named order, after the server start. It leaves out a seed that a bash line of section 7 runs into `$EVIDENCE/vars.json` with `apiseq.py`, so that no seed runs twice.
- The definition of a seed comes from protocol section 7.3, or else from the step file with a line that starts with ``Seed `SEED_<name>` ``. The next fence holds the seed, or a bash block that writes it to `$WORK`. The script writes it to `$WORK/seed_<name>` in lower case, with the extension of the `$WORK` file that this line names, or `.json`. It does not use the name of that file, because another step can save a different script under the same name. A `.py` file runs with `python`; any other file runs with `apiseq.py --vars $EVIDENCE/vars.json`.
- When no file defines a named seed, `extract_vals.py` prints the step and the seed and exits 1. `run_step.sh` then stops with exit 1.
- A fence that is not `bash` or `gherkin`, after a text line that names `` `$WORK/<file>` ``, is written to that file at its place in the script. A `.sh` file is made executable.

A step VAL that needs data that only a pytest or browser check of an earlier step creates fails in `step` scope. Create that data in a command of the earlier step that is not a pytest or browser check.

## Behavior to know

- `apiseq.py`: `${name}` takes a saved variable first, then an environment variable; an unknown name fails the step. A string that is only `${name}` keeps the type of the value. `expect` and `until` must print exactly `true` under `jq -e`. A `save` expression that gives `null` fails the step.
- `browse.py`: selectors for `click`, `tap`, `fill`, `upload` and `expect-text` must match one element (Playwright strict mode). `expect-visible`, `expect-visible-within` and `expect-hidden` use the first match. `--fake-mic` with a WebKit profile is a usage error (exit 2). `check:fits-width` compares `scrollWidth` with the smaller of `window.innerWidth` and the device width, because a mobile browser widens `innerWidth` to fit wide content. `check:axe` injects `vendor/axe.min.js` (axe-core 4.14.1, MPL-2.0, license in `vendor/axe-core-LICENSE.txt`) and fails on `serious` or `critical` violations. A `goto` that changes only the hash gets no response and passes. A failed action writes the visible page text to `page_text` in `browse.json`.
- `report.py`: a step VAL has the id `VAL_DEV_<STEP>_<n>` (or `VAL_DEV_PROTECTED`); other ids are regression VALs. Ids with a `.n` suffix are grouped under the id without it.

## Tests of the kit

```bash
python -m pytest -q tests/verify_kit
```

The browser tests (`test_browse.py`) need Chromium and WebKit from `playwright install`.

## Fixture corpus

`tests/fixtures/corpus/` is built by `tools/fixtures/build_corpus.py` (see `LICENSES.md` there). The verifier checks it with `sha256sum --strict -c MANIFEST.sha256` and never rebuilds it.
Rebuilding gives the same text, audio and structure, but not the same bytes for the PDF and EPUB files, so a rebuild needs a new `MANIFEST.sha256` in the same PR.
