# Contract: code runner, version 1 (`code-runner@1`)

## Purpose

A code runner runs learner code of one language against tests, in the browser.
The core item type `code-exercise` uses it. Learner code never runs on the server.

## Manifest fields of the kind (`kind_fields`)

| Field | Content | Rule |
|---|---|---|
| `languages` | Language ids, for example `["python"]` | At least one |
| `limits` | `{"time_ms_max", "memory_mb_max", "output_kb_max"}` | The host never sends larger limits |

The manifest also needs `frame`. `schemas` is `{}`.

## Schemas

The run message and the result message are in [messages.schema.json](messages.schema.json) (`$defs/run` and `$defs/result`).

## Messages

The frame host and the frame talk only through `postMessage` with JSON messages.
Each message has `type`, `contract` and `id`. The schema of each message is in [messages.schema.json](messages.schema.json).

| Direction | Message | Content |
|---|---|---|
| Host to frame | `init` | `locale`, `theme` (`light` or `dark`), and the content of the kind: `body`, `state`, `block` or `limits` |
| Frame to host | `ready` | The frame can take messages. Send it within 3 s after the frame loads |
| Frame to host | `resize` | `height` of the content in CSS pixels; `width` when the content is wider than the frame |
| Host to frame | `get_state` | Request for the current state or input |
| Frame to host | `state` | `value`: the current state or input |
| Frame to host | `submit` | `value`: the final input of the learner |
| Frame to host | `activity` | `action`: the learner acts. The host counts active time from these messages |
| Host to frame | `show_feedback` | `score`, `feedback`, `correct_answer`, `source_link` |
| Frame to host | `error` | `code` and `message` of a typed error |

A frame never calls the API. Only the host page sends inputs to the server.

The runner also takes `run` and sends `result`:

| Direction | Message | Content |
|---|---|---|
| Host to frame | `run` | `files` (name to text), `entry`, `tests` (`name`, `code`, `hidden`), `limits` (`time_ms`, `memory_mb`, `output_kb`) |
| Frame to host | `loading` | Optional. The frame got `run` before it can run code. The host adds 60 s, once, to its wait for `result` |
| Frame to host | `result` | The `id` of the run; per test `name`, `passed`, `message`; `stdout`, `stderr`, `timed_out`, `memory_exceeded` |

## Rules

1. Run learner code in a web worker inside the frame, never in the frame page itself.
2. Stop the worker at `limits.time_ms` and send `timed_out: true`.
3. Set a memory maximum and send `memory_exceeded: true` when the code goes above it.
4. The code has no network access and sees only the files of the run message.
5. Cut `stdout` and `stderr` at `limits.output_kb`.

## Fixtures

`fixtures/programs/{correct,wrong,loop,memory,network,file}.json`, each `{"run": <run message>, "expect": {"tests_passed": [names], "tests_failed": [names], "timed_out": bool, "memory_exceeded": bool}}`.

| Fixture | Expected result |
|---|---|
| `correct` | Each test passes |
| `wrong` | At least one test fails with a message |
| `loop` | `timed_out` is true |
| `memory` | `memory_exceeded` is true |
| `network` | The network call fails |
| `file` | A file outside the run message is not found |

## Checks

`package.manifest_valid`, `package.contract_supported`, `package.files_exist`, `package.license_spdx`, `frame.ready_3s`, `frame.round_trip`, `frame.no_network`, `frame.fits_360`, `runner.correct_passes`, `runner.wrong_fails`, `runner.timeout`, `runner.memory`, `runner.network_blocked`, `runner.file_isolation`.

## Versions

A breaking change of this contract makes a new major version. The platform supports the current and the previous major version.
A plugin of a new major version can ship a `migrate` function from the previous major body to the new body. The agent runs it through the API.

## Example

The template `templates/code-runner` runs JavaScript in a web worker made from a Blob. It counts the bytes of each `ArrayBuffer` against the memory maximum.

`plugin.json`:

```json
{
  "id": "template-runner",
  "version": "1.0.0",
  "kind": "code-runner",
  "contract": "code-runner@1",
  "title": "Template JavaScript runner",
  "description": "Runs JavaScript code of the learner in a web worker, with time and memory limits and without network.",
  "license": "Apache-2.0",
  "frame": "frame/index.html",
  "schemas": {},
  "needs": {
    "devices": [],
    "services": []
  },
  "fixtures": "fixtures",
  "kind_fields": {
    "languages": [
      "javascript"
    ],
    "limits": {
      "time_ms_max": 10000,
      "memory_mb_max": 256,
      "output_kb_max": 64
    }
  }
}
```

`fixtures/programs/loop.json`:

```json
{
  "run": {
    "type": "run",
    "contract": "code-runner@1",
    "id": "r-loop",
    "files": {
      "solution.js": "function total(xs) {\n  while (true) {}\n}\n"
    },
    "entry": "solution.js",
    "tests": [
      {
        "name": "empty list",
        "code": "if (total([]) !== 0) throw new Error('total([]) must be 0');",
        "hidden": false
      }
    ],
    "limits": {
      "time_ms": 2000,
      "memory_mb": 64,
      "output_kb": 16
    }
  },
  "expect": {
    "tests_passed": [],
    "tests_failed": [
      "empty list"
    ],
    "timed_out": true,
    "memory_exceeded": false
  }
}
```
