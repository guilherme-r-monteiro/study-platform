# Plugin architecture and plugin kit

The plugin architecture is how the platform grows to new subjects without a change to the core.
A learner who wants to learn electronics gets a circuit board. A learner who wants to learn to code gets an interpreter.
The platform does not ship these tools. It ships the contracts and the plugin kit, so that an agent builds each tool when the learner needs it, proves it offline, and installs it for one learning path.

Satisfies: `SYS_STUDY_PluginKit`, `SYS_STUDY_PluginInstall`, `SYS_STUDY_ItemTypePlugin`, `SYS_STUDY_ItemTypeCatalog`, `SYS_STUDY_PartialScore`, `SYS_STUDY_GraderFeedback`, `SYS_STUDY_DeviceNeeds`, `SYS_STUDY_SourceFormats`, `SYS_STUDY_RichText`, `SYS_STUDY_CodeItem`, `SYS_STUDY_CodeSandbox`, `SYS_STUDY_TestFeedback`, `SYS_STUDY_ToolEmbed`, `SYS_STUDY_StateCheck`, `SYS_STUDY_AudioGraderPlugin`.
Components: `CMP_PluginHost`, `CMP_PluginKit`, `CMP_FrameHost`, `CMP_GradeService`, `CMP_BuiltinItemTypes`, `CMP_BuiltinIngestors`, `CMP_PythonRunner`.
Decisions: [0015](../decisions/0015-plugin-contracts-and-kit.md), [0016](../decisions/0016-plugin-isolation.md), [0017](../decisions/0017-code-runs-in-the-browser.md).

## 1. Overview

```mermaid
flowchart TB
    kit[Plugin kit: template, contract documents, offline test tool] --> build[Agent builds a plugin]
    build --> check[Offline test tool: every check passes]
    check --> install[install_plugin through the API]
    install --> validate[Platform runs the same checks]
    validate --> enable[enable_plugin for one learning path]
    enable --> catalog[Item-type catalog shows the new schemas]
    catalog --> items[Agent writes learning items of the new type]
    items --> session[Prepared session includes the items]
    session --> frame[Frame host shows the plugin in a sandboxed frame]
    frame --> grade[Grade service grades the input]
```

## 2. Plugin kinds

The platform has six plugin kinds. Each kind has one contract.

| Kind | What it adds | Runs in | Contract parts | Built-in examples | Requirements |
|---|---|---|---|---|---|
| Item type | One kind of learning item | View: browser frame. Grade: server | Body schema, answer schema, input schema, view, grade, rating thresholds, needs | flashcard, choice, typed answer, cloze, numeric, symbolic, steps, Parsons, image region, timed drill, free recall, rubric task, practice task, code exercise, tool task | `SYS_STUDY_ItemTypePlugin`, `SYS_STUDY_PartialScore`, `SYS_STUDY_GraderFeedback` |
| Tool | One simulator or editor inside an item | Browser frame. Checks: server | State schema, load and read messages, named checks | none; the circuit board in §8.1 is the first example | `SYS_STUDY_ToolEmbed`, `SYS_STUDY_StateCheck` |
| Code runner | Runs code of one language against tests | Browser frame with a worker | Languages, run message, result schema, limits | `python-wasm` (§8.2) | `SYS_STUDY_CodeItem`, `SYS_STUDY_CodeSandbox`, `SYS_STUDY_TestFeedback` |
| Renderer | Shows one fenced block language | Browser frame | Fence languages, render message, size message | built-in renderers for math, code and tables run in the page | `SYS_STUDY_RichText` |
| Ingestor | Reads one source format | Server worker | File types, output of units, passages, figures and warnings | PDF, EPUB, HTML, Markdown, audio and video | `SYS_STUDY_SourceFormats` |
| Audio grader | Scores a recording against a reference | Server worker | Reference kinds, score, errors with times | none in the core; the kit has a test fixture | `SYS_STUDY_AudioGraderPlugin` |

The item types of the core are plugins too. They use the same contract and the same host as an agent plugin.
So the contract is tested every day by the core item types.

## 3. The plugin package

A plugin is a folder. The folder has one manifest, `plugin.json`, and the files that the manifest names.

```text
circuit-board/
  plugin.json
  schemas/
    state.schema.json
  frame/
    index.html
    main.js
  worker/
    checks.py
  fixtures/
    states/
    checks/
  README.md
```

### 3.1 Manifest

| Field | Content | Rule |
|---|---|---|
| `id` | Plugin id, kebab-case | Unique in the installation |
| `version` | Semantic version | See §6 |
| `kind` | `item-type`, `tool`, `code-runner`, `renderer`, `ingestor` or `audio-grader` | One kind per plugin |
| `contract` | Contract of the kind and its major version, for example `tool@1` | The platform supports the current and the previous major version |
| `title`, `description`, `license` | Text for the catalog | `license` is an SPDX id |
| `frame` | Entry file of the browser part | Required for item type, tool, code runner and renderer |
| `worker` | Entry file of the server part | Required for ingestor and audio grader; optional for item type and tool |
| `schemas` | Paths of the JSON Schemas of the kind | JSON Schema 2020-12 |
| `needs.devices` | Any of `microphone`, `camera`, `midi`, `keyboard`, `wide-screen` | Used by the session builder (`SYS_STUDY_DeviceNeeds`) |
| `needs.services` | Local programs or access that a part needs, for example a proof checker or network access | The session builder puts an item in a session only when the server reports each service as available |
| `fixtures` | Folder of test cases | Required: the offline test tool runs them |
| `kind_fields` | The fields of the kind, in §4 | Checked against the contract |

### 3.2 Message protocol of browser parts

The frame host and a frame talk only through `postMessage` with JSON messages.
Each message has `type`, `contract` and `id`. The contract documents give the schema of each message.

| Direction | Message | Content |
|---|---|---|
| Host to frame | `init` | Contract version, locale, theme, item body or start state, limits |
| Frame to host | `ready` | The frame can take messages |
| Frame to host | `resize` | Content height in CSS pixels |
| Host to frame | `get_state` | Request for the current state or input |
| Frame to host | `state` | The current state or input, valid against the input or state schema |
| Frame to host | `submit` | The learner submits; carries the final input |
| Frame to host | `activity` | The learner acts; feeds the active time count (`SYS_STUDY_ActiveTime`) |
| Host to frame | `show_feedback` | Grade, feedback, correct answer and source link, for the view to show in place |
| Frame to host | `error` | A typed error with a code and a message |

A frame never calls the API. Only the host page sends inputs to the server.

## 4. Contracts by kind

### 4.1 Item type

```mermaid
flowchart TB
    body[Item body: written by the agent, valid against the body schema] --> view[View in a frame: shows the body]
    view --> input[Input of the learner: valid against the input schema]
    input --> grade[Grade on the server: recipe or worker function]
    answer[Answer: valid against the answer schema, never sent to the frame before submit] --> grade
    grade --> result[Score 0 to 1, feedback, step scores, criterion levels]
    result --> rating[Rating for FSRS from the thresholds of the type]
```

| Part | Content |
|---|---|
| Body schema | What the agent writes: prompt, options, media references, parameters |
| Answer schema | The reference: correct value, tolerance, accepted forms, tests, checks, rubric |
| Input schema | What the learner gives: a choice, a text, a number with a unit, code, a tool state, a file reference, a rubric rating |
| View | Frame module that shows the body and returns the input |
| Grade | A recipe from the grade library, or a function `grade(body, answer, input, context)` in the worker |
| Rating thresholds | Two numbers: below `fail_below` the rating is 1; at or above `pass_at` the rating is 3; between them the rating is 2 (`SYS_STUDY_PartialScore`). The defaults are 0.5 and 1.0 |
| Self-rated flag | The view shows the reference and asks the learner for a rating or a rubric level per criterion |
| Variants | Optional parameter generator for template items (`SYS_STUDY_ItemVariants`) |

The answer stays on the server until the learner submits. The frame gets it only in `show_feedback`.

**Grade library.** Most item types need no server code. A recipe names a built-in grader and its parameters:

| Recipe | Use |
|---|---|
| `exact`, `choice`, `set` | One correct value, one or more options, a set in any order |
| `text` | Accepted strings with normalization and an optional similarity threshold |
| `numeric` | Value with absolute or relative tolerance and units, after unit conversion (Pint) |
| `symbolic` | Equivalence of expressions with a local algebra system (SymPy) |
| `order` | Order and indentation of lines, with distractors (Parsons) |
| `regions` | Marks against reference regions on an image |
| `tests` | Share of passed tests from a code runner result |
| `checks` | All named checks of a tool pass; the score is the share of passed checks |
| `steps` | Weighted mean of the step grades, each step with its own recipe |
| `rubric` | Weighted sum of the levels that the learner gives per criterion (`SYS_STUDY_Rubric`) |
| `self` | Rating 1 to 4 from the learner, after the reference is shown |

A grade returns `score` (0 to 1), `feedback` (Markdown), and where it applies `steps` and `criteria`.
The grade service stores the result with the input and maps the score to the FSRS rating.

### 4.2 Tool

| Part | Content |
|---|---|
| State schema | The full state of the tool: for a circuit, the parts, the wires and the probe values |
| Frame | Loads a state from `init`, lets the learner change it, returns it in `state` and `submit` |
| Checks | Named check functions with parameters, for example `probe_in_range`. Each is a recipe on state fields or a function in the worker |
| Round trip rule | A state that the frame loads and returns without a change must be equal to the state that it got |

A learning item uses a tool through the core item type `tool-task`.
Its body names the tool and the start state. Its answer lists the checks with their parameters (`SYS_STUDY_StateCheck`).

### 4.3 Code runner

| Part | Content |
|---|---|
| Languages | The language ids that the runner runs, for example `python` |
| Run message | Files, entry file, tests (name, code, hidden flag), limits (time, memory, output size) |
| Result | Per test: name, passed, message; plus standard output, standard error, `timed_out`, `memory_exceeded` |
| Limits | The runner sets a memory maximum. The host stops the worker at the time limit |
| Isolation | No network, no access to files other than the files in the run message (§5) |

A learning item uses a runner through the core item type `code-exercise`.
The view has an editor with syntax highlight. It sends the code to the runner frame of the item language through the host.
The web interface shows the result and the message of each visible test, and the count of passed hidden tests (`SYS_STUDY_TestFeedback`).

### 4.4 Renderer

| Part | Content |
|---|---|
| Fence languages | The info strings that the renderer takes, for example `abc` or `wavedrom` |
| Render message | The source text of the block and the theme |
| Result | A rendered view and its height; an `error` message for a source that it cannot render |

The core renders Markdown, math (KaTeX), code (syntax highlight) and tables in the page.
A fenced block with another language goes to the renderer plugin registered for it, in a frame. A block without a renderer shows as code.

### 4.5 Ingestor

| Part | Content |
|---|---|
| File types | Media types and file extensions that the ingestor reads |
| Input | The path of one raw file, read only, and the source record |
| Output | JSON lines: units with title, parent, order, locator span and structure origin; passages with text and locator; figures with file, page, region and caption; warnings |
| Rules | Text is Markdown with LaTeX math and tables (`SYS_STUDY_FormulaExtraction`). A passage never crosses a leaf unit |

The [corpus pipeline](corpus-pipeline.md) runs the ingestor, then the shared steps: size rules, passage ids, index.

### 4.6 Audio grader

| Part | Content |
|---|---|
| Reference kinds | `text` (for pronunciation), `audio`, `midi` or `score` (for music) |
| Input | The path of the recording and the reference of the item |
| Output | `score` (0 to 1), `errors` (start time, end time, label, message), optional `segments` with a score each |

An item type declares the audio grader that it uses. The grade service calls it in a worker.
The web interface shows each error at its time on the recording (`SYS_STUDY_AudioGraderPlugin`).

## 5. Isolation and sandboxing

```mermaid
flowchart TB
    page[Web interface page: holds the session, talks to the API] --> frame[Sandboxed frame: allow-scripts only, opaque origin]
    frame --> csp[Content security policy: no network, scripts only from the plugin folder]
    csp --> worker[Web worker for code runners: memory maximum, stopped at the time limit]
    server[Platform server] --> proc[Plugin worker process: one per server plugin]
    proc --> limits[Time limit, memory limit where the system has one, clean environment, plugin folder as working folder]
```

**Browser parts** (item views, tools, code runners, renderers) run in an `iframe` with `sandbox="allow-scripts"`.
The frame has an opaque origin. It cannot read the page, the cookies or the storage of the platform.
The server sends plugin files with a content security policy that blocks network access and loads scripts only from the plugin folder. `connect-src` allows only the folder of the plugin itself, because a code runner such as Pyodide fetches its own WebAssembly and library files; code runners also get `'wasm-unsafe-eval'`. The API stays closed to frames, because the server refuses the origin `null` (step S02C of the [roadmap](../roadmap/README.md)).
The server also rejects API requests with the origin `null`, so a frame cannot call the API.
Learner code runs in a web worker inside the runner frame. The runner sets a memory maximum, and the host stops the worker at the time limit (`SYS_STUDY_CodeSandbox`).
The learner code sees only the files of the run message, in a virtual file system.

**Server parts** (ingestors, audio graders, grade and check functions with code) run in a plugin worker: a separate Python process per plugin.
The worker gets JSON lines on standard input and writes JSON lines on standard output.
The host gives it only the files of the request, a clean environment without secrets, and the plugin folder as its working folder.
The host stops a request at its time limit, and sets a memory limit where the operating system has one (resource limits on Linux and macOS, a job object on Windows).
A server part is code that the learner installs on purpose, like an editor extension. The process boundary protects the server from a crash or a hang. It is not a security sandbox. So:

1. The contract prefers browser parts and grade recipes. A plugin needs server code only for an ingestor, an audio grader, or a check that must not trust the browser.
2. The install shows the server parts of a plugin, and the API response names them.
3. Learner code never runs on the server ([decision 0017](../decisions/0017-code-runs-in-the-browser.md)).

## 6. Versioning

| What | Rule |
|---|---|
| Contract | Each kind has a major version, for example `item-type@1`. A breaking change of a contract makes a new major version. The platform supports the current and the previous major version. |
| Plugin | Semantic version. A patch or minor version replaces the earlier one of the same major version in place. A new major version installs next to the old one. |
| Learning item | Stores its item type as `id@major`, for example `code-exercise@1`. It uses the newest installed version of that major version. |
| Input | Stores the exact plugin version that showed and graded it, so that the history stays explainable. |
| Major upgrade | New items use the new major version. Old items keep the old one while it is installed. A plugin can ship a `migrate` function from the previous major body to the new one; the agent runs it through the API. |
| Removal | A plugin version with items in a path cannot be removed. It can be disabled: its items leave the sessions and keep their records. |

## 7. The plugin kit

The plugin kit is the folder `plugin-kit/` in the repository and the `organon plugin` commands (`SYS_STUDY_PluginKit`).

```text
plugin-kit/
  README.md                 entry point for an agent: workflow, rules, commands
  contracts/
    item-type.md            one document per kind: parts, messages, rules, examples
    tool.md
    code-runner.md
    renderer.md
    ingestor.md
    audio-grader.md
    manifest.schema.json
    messages.schema.json
    grade-result.schema.json
  templates/
    item-type/              a working minimal plugin per kind, with fixtures
    tool/
    code-runner/
    renderer/
    ingestor/
    audio-grader/
  harness/
    frame-host.html         the frame host of the platform, for tests
  examples/
    circuit-board/          worked example of §8.1
    python-wasm/            worked example of §8.2
```

| Command | What it does |
|---|---|
| `organon plugin new --kind <kind> --id <id>` | Copies the template of the kind into a new folder |
| `organon plugin check <folder>` | Runs the offline test tool and writes a JSON report |
| `organon plugin pack <folder>` | Makes an archive with a content hash, for install |

### 7.1 The offline test tool

The test tool needs no network and no running platform server. It writes a JSON report: one entry per check, with `id`, `status` (`passed`, `failed`, `skipped`) and `message`.
The agent reads the report and corrects the plugin until every check passes.

| Check group | Checks | Kinds |
|---|---|---|
| Package | Manifest valid; contract version supported; each named file exists; license is an SPDX id | All |
| Schemas | Each schema is valid JSON Schema 2020-12; each fixture body, answer, input and state is valid against its schema | Item type, tool |
| Grade | Each grade fixture (body, answer, input) gives the expected score within 0.001, and feedback where the fixture expects it | Item type |
| Checks | Each check fixture (state, check, parameters) gives the expected result | Tool |
| Frame | In a headless browser with the network blocked: the frame sends `ready` within 3 s; each fixture state or body round-trips through `init` and `get_state`; no network request is made; the content fits 360 CSS pixels or reports its width for a sideways scroll | Item type, tool, renderer, code runner |
| Runner | Fixture programs: a correct program passes; a wrong program fails with a message; an endless loop stops with `timed_out`; a large allocation stops with `memory_exceeded`; a network call fails; a file outside the run message is not found | Code runner |
| Ingestor | Each fixture file gives the expected unit tree, passage count and locators; no passage crosses a leaf unit | Ingestor |
| Audio grader | Each fixture recording gives the expected score within the fixture tolerance and the expected error times within 0.2 s | Audio grader |
| Worker | The worker starts, answers a health request and stops in the time limit | Kinds with a worker |

The frame checks use Playwright with a local Chromium. The kit installs both at install time, so that the checks run offline.

### 7.2 Install through the API

```mermaid
flowchart TB
    req[install_plugin: folder path or archive] --> copy[Copy to the plugin folder: plugins/id/version]
    copy --> part{Server part?}
    part -->|no| run[Run the offline test tool on the copy]
    run --> ok{All checks pass?}
    ok -->|yes| reg[Register the plugin version]
    part -->|yes| static[Run the static package checks]
    static --> sound{All checks pass?}
    sound -->|yes| wait[Register as awaiting_confirmation]
    wait --> confirm[Learner confirms in the web interface]
    confirm --> late[Run the offline test tool, worker checks included]
    late --> good{All checks pass?}
    good -->|yes| reg
    ok -->|no| reject[Reject: return each failed check; remove the copy]
    sound -->|no| reject
    good -->|no| reject
    reg --> enable[enable_plugin: path id, plugin id, major version]
    enable --> cat[Catalog of the path lists the plugin]
```

1. `install_plugin` copies the plugin. For a plugin without a server part, it runs the same checks as the kit and registers the version only if every check passes (`SYS_STUDY_PluginInstall`). For a plugin with a server part, it runs only the static package checks and registers the version as `awaiting_confirmation`. The worker checks run after the learner confirms the plugin in the web interface. `enable_plugin` accepts it only after these checks pass ([decision 0016](../decisions/0016-plugin-isolation.md)).
2. An installed plugin is enabled for no path. `enable_plugin` enables it for the one path that the agent names.
3. `get_item_types` returns the item types enabled for a path, each with its schemas, its needs and its recipe (`SYS_STUDY_ItemTypeCatalog`).
4. `add_items` rejects an item whose type is not enabled for its path, or whose body or answer breaks a schema.
5. `disable_plugin` removes the items of the plugin from the sessions of the path. Their records stay.

### 7.3 The agent workflow

```mermaid
flowchart TB
    ask[Learner asks for a new way to practice] --> cat[Agent reads the catalog: is a plugin already installed?]
    cat -->|yes| enable[Enable it for the path]
    cat -->|no| kind[Agent chooses the plugin kind from the kit README]
    kind --> new[organon plugin new]
    new --> write[Agent writes the schemas, the frame, the checks and the fixtures]
    write --> check[organon plugin check]
    check -->|a check fails| write
    check -->|all pass| install[install_plugin through the API]
    install --> enable
    enable --> items[Agent writes items of the new type, with citations]
    items --> try[Learner tries one item; flags it if it is wrong]
```

The kit README tells the agent four rules:

1. Prefer a browser part and a grade recipe. Write server code only when §5 says so.
2. Use an open-source library with a license that allows the use, and put it in the plugin folder. A GPL library is acceptable in a frame, because the frame is a separate program from the platform.
3. Write fixtures for each case that the learner can reach, including wrong inputs.
4. Do not change the core. If a contract cannot express the need, report the gap to the learner.

## 8. Worked examples

These examples are at contract level. They show what the agent writes. They are not code of the platform.

### 8.1 Electronics: a circuit board tool

The learner wants to learn basic electronics and asks for a board where LEDs light and circuits run.

```mermaid
flowchart TB
    tool[Tool plugin circuit-board: frame with a board, parts, wires and a simulator] --> item[Core item type tool-task]
    item --> body[Body: instructions and a start state with a 9 V battery and an LED]
    item --> answer[Answer: checks such as LED current between 5 and 20 mA]
    body --> learner[Learner adds a resistor and closes the circuit; the LED lights]
    learner --> state[Final state: parts, wires, probe values]
    answer --> check[Worker check re-computes the circuit from the parts and wires]
    state --> check
    check --> grade[Score: share of passed checks; feedback per check]
```

Manifest:

```json
{
  "id": "circuit-board",
  "version": "1.0.0",
  "kind": "tool",
  "contract": "tool@1",
  "title": "Circuit board",
  "description": "Breadboard with batteries, resistors, LEDs, switches and probes. Runs a DC simulation in the browser.",
  "license": "MIT",
  "frame": "frame/index.html",
  "worker": "worker/checks.py",
  "schemas": { "state": "schemas/state.schema.json" },
  "needs": { "devices": ["wide-screen"], "services": [] },
  "fixtures": "fixtures/",
  "kind_fields": {
    "checks": {
      "probe_in_range": { "params": ["probe", "quantity", "min", "max"] },
      "led_lit": { "params": ["part"] },
      "part_count": { "params": ["type", "min", "max"] }
    }
  }
}
```

State (summary of `state.schema.json`):

| Field | Content |
|---|---|
| `parts` | List of parts: `id`, `type` (`battery`, `resistor`, `led`, `switch`, `probe`), `value` with a unit, pin positions |
| `wires` | List of wires: from pin, to pin |
| `probes` | Values that the frame computed: per probe, volts and amperes |

Item that the agent writes, for the leaf unit "Ohm's law and LEDs":

```json
{
  "type": "tool-task@1",
  "unit": "u-ohm-led",
  "body": {
    "prompt": "Light the LED from the 9 V battery. Keep the LED current between 5 and 20 mA.",
    "tool": "circuit-board@1",
    "start_state": { "parts": [{ "id": "b1", "type": "battery", "value": "9 V" }, { "id": "d1", "type": "led", "value": "red" }], "wires": [] }
  },
  "answer": {
    "checks": [
      { "check": "led_lit", "part": "d1" },
      { "check": "probe_in_range", "probe": "d1", "quantity": "current", "min": 0.005, "max": 0.020 }
    ]
  },
  "citations": [{ "passage": "p-ohm-led-04", "quote": "a series resistor limits the current through the LED" }]
}
```

Why the checks run in the worker: the frame reports the probe values, but a check must not trust the browser. The worker re-computes the circuit from `parts` and `wires` with the same solver, then runs the checks. The frame and the worker share the solver code in the plugin.

Fixtures that the agent writes: a correct circuit (both checks pass), an LED without a resistor (current check fails), an open circuit (the LED is not lit), and a state that round-trips without change.

### 8.2 Programming: a code interpreter runner

The learner studies programming and wants to run code in the browser, also on the phone.

Manifest:

```json
{
  "id": "python-wasm",
  "version": "1.0.0",
  "kind": "code-runner",
  "contract": "code-runner@1",
  "title": "Python in the browser",
  "description": "Runs Python with Pyodide in a web worker. No network. Works on the phone.",
  "license": "MPL-2.0",
  "frame": "frame/index.html",
  "schemas": {},
  "needs": { "devices": ["keyboard"], "services": [] },
  "fixtures": "fixtures/",
  "kind_fields": {
    "languages": ["python"],
    "limits": { "time_ms_max": 10000, "memory_mb_max": 256, "output_kb_max": 64 }
  }
}
```

Run message from the host and result from the runner:

```json
{
  "type": "run",
  "contract": "code-runner@1",
  "id": "r-81",
  "files": { "solution.py": "def total(xs):\n    return sum(xs)\n" },
  "entry": "solution.py",
  "tests": [
    { "name": "empty list", "code": "assert total([]) == 0", "hidden": false },
    { "name": "three numbers", "code": "assert total([1, 2, 3]) == 6", "hidden": false },
    { "name": "negative numbers", "code": "assert total([-1, 1]) == 0", "hidden": true }
  ],
  "limits": { "time_ms": 3000, "memory_mb": 128, "output_kb": 16 }
}
```

```json
{
  "type": "result",
  "contract": "code-runner@1",
  "id": "r-81",
  "tests": [
    { "name": "empty list", "passed": true, "message": "" },
    { "name": "three numbers", "passed": true, "message": "" },
    { "name": "negative numbers", "passed": true, "message": "" }
  ],
  "stdout": "",
  "stderr": "",
  "timed_out": false,
  "memory_exceeded": false
}
```

Item that the agent writes, for the leaf unit "Loops":

```json
{
  "type": "code-exercise@1",
  "unit": "u-loops",
  "body": {
    "prompt": "Write a function `total(xs)` that returns the sum of a list of numbers.",
    "language": "python",
    "starter_files": { "solution.py": "def total(xs):\n    pass\n" },
    "entry": "solution.py"
  },
  "answer": {
    "tests": [
      { "name": "empty list", "code": "assert total([]) == 0", "hidden": false },
      { "name": "three numbers", "code": "assert total([1, 2, 3]) == 6", "hidden": false },
      { "name": "negative numbers", "code": "assert total([-1, 1]) == 0", "hidden": true }
    ],
    "limits": { "time_ms": 3000, "memory_mb": 128 }
  },
  "citations": [{ "passage": "p-loops-11", "quote": "a for loop visits each element of the list" }]
}
```

How it runs:

1. The view of `code-exercise` shows the prompt and an editor (CodeMirror 6) with the starter file.
2. On "Run", the host gets the visible tests from the server and sends a `run` message to the `python-wasm` frame. The result shows each visible test.
3. On "Submit", the server sends all tests, hidden tests included, to the host for one run, and receives the result as the input.
4. The `tests` recipe gives the score: passed tests ÷ all tests. The rating comes from the thresholds of `code-exercise`.

The hidden tests reach the browser of the learner at submit time. The learner can see them with the browser tools.
This is accepted: the platform serves one learner, and the hidden tests protect the practice, not an exam.

Pyodide and its packages are files in the plugin folder, so the runner works without network. The browser caches them after the first use.
A runner for another language, for example JavaScript or SQL (SQLite compiled to WebAssembly), uses the same contract.

### 8.3 What the two examples prove

| Property | Circuit board | Python runner |
|---|---|---|
| Built from the kit template, no core change | Yes | Yes |
| Proved offline by the test tool before install | Yes | Yes |
| Enabled for one path only | Electronics path | Programming path |
| Runs in a sandboxed frame without network | Yes | Yes, plus a worker with limits |
| Grade without a language model | Checks in the worker | `tests` recipe |
| Runs on the phone | No: it asks for a wide screen, so the session builder puts its items in computer sessions only (`SYS_STUDY_DeviceNeeds`) | Yes |
