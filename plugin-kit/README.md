# Organon plugin kit

The plugin kit lets an agent add a new way to practice, a new source format or a new grader to Organon without a change to the core.
A plugin is a folder with a manifest (`plugin.json`), its schemas, its browser part or its server part, and its fixtures.
The kit gives one contract document, one working template and one offline test tool for each of the six plugin kinds.

## Plugin kinds

| Kind | Use it to add | Runs in | Contract |
|---|---|---|---|
| `item-type` | One kind of learning item: body, answer, input, view and grade | Browser frame; grade on the server | [contracts/item-type.md](contracts/item-type.md) |
| `tool` | One simulator or editor inside an item, with named checks on its state | Browser frame; checks on the server | [contracts/tool.md](contracts/tool.md) |
| `code-runner` | Runs learner code of one language against tests | Browser frame with a web worker | [contracts/code-runner.md](contracts/code-runner.md) |
| `renderer` | Shows one fenced block language in rich text | Browser frame | [contracts/renderer.md](contracts/renderer.md) |
| `ingestor` | Reads one source format into units, passages, figures and warnings | Server worker | [contracts/ingestor.md](contracts/ingestor.md) |
| `audio-grader` | Scores a recording against a reference, with errors at their times | Server worker | [contracts/audio-grader.md](contracts/audio-grader.md) |

## Install

The frame and runner check groups open the frame in a headless Chromium.
Install Chromium once, when you install Organon: `python -m playwright install chromium`.
After that, `organon plugin check` needs no network.
When Chromium is missing, each frame and runner check has the status `failed` with the message `chromium not installed`.

## Frame side

A browser plugin talks to the platform only through messages.
`lib/frame-client.js` is the frame side of the message protocol, as an ES module: `ready(contract)`, `onInit(fn)`, `onGetState(fn)`, `submit(input)`, `state(value)`, `resize()`, `activity(action)`, `onShowFeedback(fn)`, `onRun(fn)`, `result(value)` and `error(code, message)`.
Each template with a frame has a copy of it in `frame/frame-client.js`.
The frame runs in `<iframe sandbox="allow-scripts">`: it cannot read the page, cannot call the API and can fetch only files of its own plugin folder.

## Workflow

1. Read the catalog of the learning path. If a plugin that does the work is already installed, enable it and stop.
2. Choose the plugin kind from the table above.
3. Make a new plugin from the template of the kind: `organon plugin new --kind <kind> --id <id> [--dest <folder>]`.
4. Write the schemas, the frame or the worker, and the fixtures. Read the contract document of the kind first.
5. Run the offline test tool: `organon plugin check <folder> [--report <file>]`. It needs no network and no running server.
6. Read the report. Correct the plugin until no check has the status `failed`.
7. Make the archive: `organon plugin pack <folder> [--out <dir>]`. It runs the check first and stops on a failure.
8. Install the folder or the archive through the API (`install_plugin`), then enable it for one learning path.

## Rules

1. Prefer a browser part and a grade recipe. Write server code only for an ingestor, an audio grader, or a check that must not trust the browser.
2. Use an open-source library with a license that allows the use, and put it in the plugin folder. A GPL library is acceptable in a frame, because the frame is a separate program from the platform.
3. Write fixtures for each case that the learner can reach, including wrong inputs.
4. Do not change the core. If a contract cannot express the need, report the gap to the learner.

## Commands

| Command | Result |
|---|---|
| `organon plugin new --kind <kind> --id <id> [--dest <folder>]` | Copies the template of the kind to `<dest>/<id>` and sets `id` in `plugin.json`. Exit 0. Exit 2 when the target exists; then nothing changes |
| `organon plugin check <folder> [--report <file>]` | Runs each check group of the kind. Writes the report to `<file>` (default `<folder>/check-report.json`) and prints it. Exit 0 when no check has `failed`, else exit 1 |
| `organon plugin pack <folder> [--out <dir>]` | Runs `check` first and stops with exit 1 on a failure. Else writes `<out>/<id>-<version>-<first 12 hex of sha256>.zip` and prints `{"archive": "<path>", "sha256": "<64 hex>"}`. The same folder always gives the same bytes |

## The report

```json
{
  "plugin_id": "my-tool",
  "version": "1.0.0",
  "kind": "tool",
  "contract": "tool@1",
  "checks": [
    {"id": "package.manifest_valid", "group": "package", "status": "passed", "message": "ok"},
    {"id": "checks.fixtures_match", "group": "checks", "status": "skipped", "message": "needs step S02B"}
  ],
  "passed": true
}
```

`passed` is true when no check has the status `failed`. A check with the status `skipped` belongs to a check group that a later version of the tool adds.

## Check groups

| Group | Checks | Kinds |
|---|---|---|
| `package` | `package.manifest_valid`, `package.contract_supported`, `package.files_exist`, `package.license_spdx` | All |
| `schemas` | `schemas.valid_2020_12`, `schemas.fixtures_valid` | Item type, tool |
| `grade` | `grade.fixtures_match` | Item type |
| `checks` | `checks.fixtures_match` | Tool |
| `frame` | `frame.ready_3s`, `frame.round_trip`, `frame.no_network`, `frame.fits_360` | Item type, tool, renderer, code runner |
| `runner` | `runner.correct_passes`, `runner.wrong_fails`, `runner.timeout`, `runner.memory`, `runner.network_blocked`, `runner.file_isolation` | Code runner |
| `ingestor` | `ingestor.fixtures_match`, `ingestor.output_valid`, `ingestor.passage_in_leaf` | Ingestor |
| `audio` | `audio.fixtures_match` | Audio grader |
| `worker` | `worker.health` | Each plugin with a `worker` |

## Folder

```text
plugin-kit/
  README.md                       this file
  contracts/                      one document per kind and the JSON Schemas of the contracts
    manifest.schema.json          plugin.json
    messages.schema.json          messages between the frame host and a frame
    grade-result.schema.json      result of one grade
    ingestor-output.schema.json   one JSON line of ingestor output
    worker-messages.schema.json   requests and replies of the worker protocol
    spdx-ids.json                 the SPDX license ids that the license check accepts
  lib/organon_worker.py           the JSON-lines loop of a server worker
  templates/<kind>/               one working plugin per kind
  harness/                        the frame host for the frame checks
  examples/                       worked examples: examples/circuit-board is a tool with a frame, a worker and check fixtures
```

## Versions

Each contract has a major version, for example `tool@1`. A breaking change of a contract makes a new major version.
The platform supports the current and the previous major version of each contract.
A plugin uses semantic versions. A new major version of a plugin can ship a `migrate` function from the previous major body to the new body.
