# Contract: tool, version 1 (`tool@1`)

## Purpose

A tool adds one simulator or editor that an item uses, for example a circuit board.
The learner changes the state of the tool. Named checks on the final state give the grade, through the core item type `tool-task`.

## Manifest fields of the kind (`kind_fields`)

| Field | Content | Rule |
|---|---|---|
| `checks` | `{"<check name>": {"params": [names], "recipe"?: "<recipe>", "field"?: "<state field>", "worker"?: true}}` | At least one check. A check is a recipe on a state field, for example `state_field_range`, or the method `check` of the worker |

The manifest also needs `frame` and `schemas.state`. `worker` is optional; use it only for a check that must not trust the browser.

## Check recipes

| Recipe | Params | True when |
|---|---|---|
| `state_field_range` | `path`, `min`, `max` | The value at `path` is a number and `min <= value <= max` |
| `state_field_equals` | `path`, `value` | The value at `path` equals `value` as JSON |
| `state_count_where` | `path` (a list), `field`, `value`, `min`, `max` | The count of list elements whose `field` equals `value` is in `min` to `max` |

A path has the form `a.b[0].c`. A path that does not exist gives false.
In the manifest, the `field` of a check names the `path`. The fixture gives the other params.

## Schemas

| Schema | Content |
|---|---|
| `schemas.state` | The full state of the tool. JSON Schema 2020-12 |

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

For a tool, `init` has `state`. `state` and `submit` carry a state that is valid against `schemas.state`.

## Rules

1. Round trip: a state that the frame loads and returns without a change is equal to the state that it got.
2. A worker check method gets `{"state", "check", "params"}` and returns `{"passed": bool, "message"}`.
3. The frame makes no network request. It loads files only from the plugin folder.

## Fixtures

| Files | Content |
|---|---|
| `fixtures/states/*.json` | One state each, valid against `schemas.state` |
| `fixtures/checks/*.json` | `{"state", "check", "params", "expected": bool}` |

## Checks

`package.manifest_valid`, `package.contract_supported`, `package.files_exist`, `package.license_spdx`, `schemas.valid_2020_12`, `schemas.fixtures_valid`, `checks.fixtures_match`, `frame.ready_3s`, `frame.round_trip`, `frame.no_network`, `frame.fits_360`, and `worker.health` when the plugin has a worker.

## Versions

A breaking change of this contract makes a new major version. The platform supports the current and the previous major version.
A plugin of a new major version can ship a `migrate` function from the previous major body to the new body. The agent runs it through the API.

## Example

The template `templates/tool` is a counter with plus and minus buttons.

`plugin.json`:

```json
{
  "id": "template-tool",
  "version": "1.0.0",
  "kind": "tool",
  "contract": "tool@1",
  "title": "Template counter",
  "description": "A counter with plus and minus buttons. Its state is one integer.",
  "license": "Apache-2.0",
  "frame": "frame/index.html",
  "schemas": {
    "state": "schemas/state.schema.json"
  },
  "needs": {
    "devices": [],
    "services": []
  },
  "fixtures": "fixtures",
  "kind_fields": {
    "checks": {
      "count_in_range": {
        "recipe": "state_field_range",
        "field": "count",
        "params": [
          "min",
          "max"
        ]
      }
    }
  }
}
```

`fixtures/checks/out-of-range.json`:

```json
{
  "state": {
    "count": 7
  },
  "check": "count_in_range",
  "params": {
    "min": 1,
    "max": 5
  },
  "expected": false
}
```
