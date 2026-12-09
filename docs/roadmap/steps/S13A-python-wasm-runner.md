# S13A: Python code runner plugin built with the kit

Wave 4. Model class: strong model (worker limits and Pyodide in a sandboxed frame). Size: M. Slice: 13.

## 1. Goal

Build `python-wasm`, the first code runner, with the plugin kit, as the proof of the code-runner contract.
It runs learner Python code with Pyodide in a Web Worker inside a sandboxed frame, with no network, a time limit, a memory limit and access only to the files of the run message. It works on the computer and on the phone.

- System requirements delivered: `SYS_STUDY_CodeSandbox` (network blocked, time and memory limits, files of the item only), `SYS_STUDY_CodeItem` (the runner part; S13B adds the `code-exercise` item type and its editor).
- Acceptance scenarios moved forward: `VAL_STUDY_PracticeWithFeedback`.

## 2. Depends on

| Step | What it gives |
|---|---|
| S02C | The frame host, the runner check group, the content security policy with `'wasm-unsafe-eval'` and `connect-src <plugin folder>` for code runners, and the test harness with `mode=run` |

## 3. Architecture slice

Components: `CMP_PythonRunner`, `CMP_FrameHost` (use only). Read first: [plugin-architecture.md §4.3, §5, §7.1 and §8.2](../../architecture/plugin-architecture.md), [decision 0017](../../decisions/0017-code-runs-in-the-browser.md), `plugin-kit/contracts/code-runner.md`.

### 3.1 Plugin

Folder `plugins/builtin/python-wasm/`, made with `organon plugin new --kind code-runner --id python-wasm`. The manifest is the manifest of plugin-architecture §8.2 with `"license": "MPL-2.0"` (the license of Pyodide, which the folder holds) and `kind_fields.languages: ["python"]`, `kind_fields.limits: {"time_ms_max": 10000, "memory_mb_max": 256, "output_kb_max": 64}`.

```text
plugins/builtin/python-wasm/
  plugin.json  README.md  LICENSE-pyodide.txt
  frame/index.html  frame/main.js  frame/runner-worker.js  frame/frame-client.js
  frame/pyodide/         the files of the npm package pyodide 314.0.8 that a run needs:
                         pyodide.mjs, pyodide.asm.js, pyodide.asm.wasm, python_stdlib.zip, pyodide-lock.json
  fixtures/programs/correct.json  wrong.json  loop.json  memory.json  network.json  file.json
tools/vendor/fetch-pyodide.sh    downloads pyodide 314.0.8 once, checks the SHA-256 of each file against
                                  tools/vendor/pyodide-314.0.8.sha256, copies the files above
```

The Pyodide files are committed, so the install and the runner need no network.

### 3.2 Run flow

```mermaid
flowchart TB
    host[Host sends run: files, entry, tests, limits] --> frame[Frame main.js]
    frame --> worker[New Web Worker from a Blob: runner-worker.js text]
    worker --> load[importScripts of pyodide from the plugin folder; loadPyodide with indexURL of the plugin folder]
    load --> fs[Write only the run files to /work in the virtual file system; chdir /work]
    fs --> tests[For each test: run entry then the test code in a fresh namespace]
    tests --> result[Post result to the frame]
    frame --> timer{Time limit reached?}
    timer -->|yes| kill[worker.terminate; result with timed_out true; next run starts a new worker]
    timer -->|no| send[Frame sends result to the host]
```

| Rule | Detail |
|---|---|
| Worker | Made with `new Worker(URL.createObjectURL(new Blob([source])))`, because an opaque-origin frame cannot start a worker from a URL. The worker inherits the frame policy |
| Load | Pyodide loads once per worker. The frame keeps one warm worker between runs; a time out or a memory failure replaces it |
| Time | The frame starts a timer of `limits.time_ms` (at most `time_ms_max`) at the `run`. When it ends, the frame calls `worker.terminate()` and returns `timed_out: true` and every test not yet reported as failed with the message `time limit` |
| Memory | Each test runs with `tracemalloc` started and a `sys.settrace` line hook that raises `MemoryError` when the traced memory is above `limits.memory_mb`. A `MemoryError` from Python or from the WebAssembly allocator gives `memory_exceeded: true`. The limit is checked at each line event, so one large allocation that the WebAssembly memory can hold is found at the next line; the README states this limit |
| Network | `connect-src` allows only the plugin folder, so `pyodide.http` and `js.fetch` to other URLs fail. Python sockets do not exist in Pyodide. `micropip` is not loaded |
| Files | The virtual file system holds only `/work/<run files>`. A read of any other path under `/work` or of the plugin files fails with `FileNotFoundError` |
| Output | `stdout` and `stderr` are cut to `limits.output_kb` kilobytes, with the text `[output cut]` at the end |
| Result | The result message of plugin-architecture §8.2, valid against `messages.schema.json` |

### 3.3 Fixtures

| Fixture | Program and tests | Expect |
|---|---|---|
| `correct` | `def total(xs): return sum(xs)`; tests `empty list`, `three numbers`, hidden `negative numbers` | all three pass |
| `wrong` | `def total(xs): return 0`; test `three numbers` | `three numbers` fails with a message that has `AssertionError` |
| `loop` | `while True: pass` in the entry; limit 1000 ms | `timed_out: true` |
| `memory` | `x = [0] * (400 * 1024 * 1024)`; then `y = 1`; limit 64 MB | `memory_exceeded: true` |
| `network` | test `import urllib.request; urllib.request.urlopen("http://example.org", timeout=2)` | the test fails |
| `file` | Only `solution.py` in the run. Test `outside files` with the code `for p in ["/work/../etc/passwd", "secret.txt", "/plugins/python-wasm/plugin.json"]:` then, per path, `open(p).read()` in a `try` whose `except FileNotFoundError` goes to the next path, and `raise AssertionError("read " + p)` after a read that works | the test passes |

### 3.4 Must not change

`organon/web/static/js/frame-host.js`, `organon/api/plugin_files.py`, `organon/kit/`, `plugin-kit/contracts/`, `pscpp/`, `testes/`, `tools/verify/`, `tests/fixtures/corpus/`.

## 4. Frameworks and libraries

Pyodide 314.0.8 (MPL-2.0), vendored. No Python package. Playwright 1.65.3 for the kit checks (Chromium) and the VALs (Chromium and WebKit).

## 5. Files to create or change

```text
plugins/builtin/python-wasm/   (tree of §3.1)
tools/vendor/fetch-pyodide.sh  tools/vendor/pyodide-314.0.8.sha256
plugin-kit/examples/python-wasm/README.md   points to the built-in folder and explains each part
tests/integration/test_python_wasm_kit.py
tests/e2e/test_python_wasm_phone.py
```

## 6. Tests to write first

| Test | Proves |
|---|---|
| `test_python_wasm_kit.py::test_kit_check_passes_with_every_runner_check` | `run_checks` gives each `runner.*` and `frame.*` check `passed` |
| `test_python_wasm_kit.py::test_vendored_files_match_hashes` | Each file of `frame/pyodide/` has the SHA-256 of `pyodide-314.0.8.sha256` |
| `test_python_wasm_phone.py::test_correct_program_runs_on_pixel_profile` | The harness gives `run-ok` and three passed tests on the Pixel 7 profile |
| `test_python_wasm_phone.py::test_run_after_timeout_works` | A `correct` run after a `loop` run passes |

## 7. VALs

Setup: [protocol §3](../verification-protocol.md#3-setup-from-a-clean-clone) with `STEP=S13A`, then `serve.sh start`. `R` is the runner folder:

```bash
export R=$PWD/plugins/builtin/python-wasm
if unshare -rn true 2>/dev/null; then export NET="unshare -rn"; else export NET=""; fi
```

```gherkin
Scenario: VAL_DEV_S13A_1 The runner passes every kit check offline
  # covers: SYS_STUDY_CodeSandbox, SYS_STUDY_CodeItem
  Given the python-wasm folder
  When the verifier runs organon plugin check with the network off where the host allows it
  Then the report passes and the six runner checks and the four frame checks are passed
```

```bash
run_val.sh VAL_DEV_S13A_1 -- "\$NET organon plugin check $R --report $EVIDENCE/python-wasm.json > /dev/null && jq -e '.passed and ([.checks[] | select(.group == \"runner\" and .status == \"passed\")] | length == 6) and ([.checks[] | select(.group == \"frame\" and .status == \"passed\")] | length == 4)' $EVIDENCE/python-wasm.json"
```

Pass condition: exit 0.

```gherkin
Scenario: VAL_DEV_S13A_2 Learner code runs against tests in the browser on each profile
  # covers: SYS_STUDY_CodeItem
  Given the correct fixture program
  When the harness sends the run message on each profile
  Then the three tests pass and nothing leaves 127.0.0.1
```

```bash
run_val.sh VAL_DEV_S13A_2 -- "browse.py --val VAL_DEV_S13A_2 --do \"goto:/_test/harness?dir=$R&fixture=fixtures/programs/correct.json&mode=run\" --do 'expect-visible-within:[data-testid=harness-status]:has-text(\"run-ok\")=30000' --do 'eval:JSON.parse(document.querySelector(\"[data-testid=harness-output]\").textContent).tests.map(t => t.passed)=[true,true,true]' --do 'check:no-external' --do 'check:fits-width' --do 'check:touch-targets' --do 'check:console-clean' --do 'check:axe' --do 'shot:correct'"
```

Pass condition: exit 0. The first Pyodide load can take up to 30 s on the iPhone profile; later runs reuse the warm worker.

```gherkin
Scenario: VAL_DEV_S13A_3 The sandbox stops an endless loop, a large allocation, a network call and a file read
  # covers: SYS_STUDY_CodeSandbox
  Given the four limit fixtures
  When the harness runs each one on the desktop and Pixel 7 profiles
  Then the results are timed_out, memory_exceeded, a failed network test and a passed file test, with no outside request
```

```bash
run_val.sh VAL_DEV_S13A_3.1 -- "browse.py --val VAL_DEV_S13A_3 --profiles desktop,pixel7 --do \"goto:/_test/harness?dir=$R&fixture=fixtures/programs/loop.json&mode=run\" --do 'expect-visible-within:[data-testid=harness-status]:has-text(\"run-ok\")=30000' --do 'eval:JSON.parse(document.querySelector(\"[data-testid=harness-output]\").textContent).timed_out=true' --do 'shot:loop'"
run_val.sh VAL_DEV_S13A_3.2 -- "browse.py --val VAL_DEV_S13A_3 --profiles desktop,pixel7 --do \"goto:/_test/harness?dir=$R&fixture=fixtures/programs/memory.json&mode=run\" --do 'expect-visible-within:[data-testid=harness-status]:has-text(\"run-ok\")=30000' --do 'eval:JSON.parse(document.querySelector(\"[data-testid=harness-output]\").textContent).memory_exceeded=true' --do 'shot:memory'"
run_val.sh VAL_DEV_S13A_3.3 -- "browse.py --val VAL_DEV_S13A_3 --profiles desktop,pixel7 --do \"goto:/_test/harness?dir=$R&fixture=fixtures/programs/network.json&mode=run\" --do 'expect-visible-within:[data-testid=harness-status]:has-text(\"run-ok\")=30000' --do 'eval:JSON.parse(document.querySelector(\"[data-testid=harness-output]\").textContent).tests.every(t => !t.passed)=true' --do 'check:no-external' --do 'shot:network'"
run_val.sh VAL_DEV_S13A_3.4 -- "browse.py --val VAL_DEV_S13A_3 --profiles desktop,pixel7 --do \"goto:/_test/harness?dir=$R&fixture=fixtures/programs/file.json&mode=run\" --do 'expect-visible-within:[data-testid=harness-status]:has-text(\"run-ok\")=30000' --do 'eval:JSON.parse(document.querySelector(\"[data-testid=harness-output]\").textContent).tests.every(t => t.passed)=true' --do 'shot:file'"
```

Pass condition: each command exits 0. Limit: chromium-only for the loop and memory fixtures, because WebKit has no CPU throttle and its memory errors differ; VAL_DEV_S13A_2 covers WebKit.

```gherkin
Scenario: VAL_DEV_S13A_4 A run after a time out still works in the same page
  # covers: SYS_STUDY_CodeSandbox
  Given the harness ran the loop fixture
  When the harness runs the correct fixture in the same page
  Then the three tests pass
```

```bash
run_val.sh VAL_DEV_S13A_4 -- "browse.py --val VAL_DEV_S13A_4 --profiles desktop,pixel7 --do \"goto:/_test/harness?dir=$R&fixture=fixtures/programs/loop.json&mode=run\" --do 'expect-visible-within:[data-testid=harness-status]:has-text(\"run-ok\")=30000' --do 'eval:window.harnessRun(\"fixtures/programs/correct.json\").then(r => r.tests.map(t => t.passed))=[true,true,true]'"
```

Pass condition: exit 0. The harness page exposes `window.harnessRun(fixture) -> Promise<result>` in `mode=run` (this step adds it to the harness of S02C).

```gherkin
Scenario: VAL_DEV_S13A_5 The vendored Pyodide files are the pinned release
  # covers: SYS_STUDY_CodeItem
  Given the runner folder
  When the verifier checks the hash file
  Then each file matches, and the manifest names Pyodide's license
```

```bash
run_val.sh VAL_DEV_S13A_5 -- "(cd $R/frame/pyodide && sha256sum --strict -c $PWD/tools/vendor/pyodide-314.0.8.sha256) && jq -e '.license == \"MPL-2.0\" and .kind == \"code-runner\"' $R/plugin.json && test -s $R/LICENSE-pyodide.txt"
```

Pass condition: exit 0.

```gherkin
Scenario: VAL_DEV_S13A_6 The tests pass
  # covers: SYS_STUDY_CodeSandbox, SYS_STUDY_CodeItem
  When the verifier runs pytest
  Then no test fails
```

```bash
run_val.sh VAL_DEV_S13A_6 -- "python -m pytest -q tests testes"
```

Pass condition: exit 0. After the last VAL: `serve.sh stop`.

## 8. Out of scope

- The `code-exercise` item type, the editor, Run and Submit in a session, hidden test counts in the view (S13B).
- Runners for other languages.
- Python packages beyond the standard library of Pyodide.
