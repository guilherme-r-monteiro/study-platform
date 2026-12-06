# Contract: item type, version 1 (`item-type@1`)

## Purpose

An item type adds one kind of learning item to Organon: what the agent writes (the body), the reference (the answer), what the learner gives (the input), the view in a frame, and the grade.
Most item types need no server code: the grade is a recipe from the grade library.

## Manifest fields of the kind (`kind_fields`)

| Field | Content | Rule |
|---|---|---|
| `grade` | `{"recipe": "<name>", "params"?: {...}}` or `{"worker": true}` | Recipes: `exact`, `choice`, `set`, `text`, `numeric`, `symbolic`, `order`, `regions`, `tests`, `checks`, `steps`, `rubric`, `self`. `{"worker": true}` calls the method `grade` of the worker |
| `thresholds` | `{"fail_below": x, "pass_at": y}` | Below `fail_below` the rating is 1; at or above `pass_at` the rating is 3; between them the rating is 2. The defaults are 0.5 and 1.0 |
| `self_rated` | Boolean | When true, the view shows the reference and asks the learner for a rating |

The manifest also needs `frame` and `schemas.body`, `schemas.answer` and `schemas.input`. `worker` is optional.

## Schemas

| Schema | Content |
|---|---|
| `schemas.body` | What the agent writes: prompt, options, media references, parameters |
| `schemas.answer` | The reference: correct value, tolerance, accepted forms, tests, checks, rubric |
| `schemas.input` | What the learner gives |

Each schema is JSON Schema 2020-12. A grade gives a result that is valid against [grade-result.schema.json](grade-result.schema.json): `score` from 0 to 1, `feedback` in Markdown, and optional `steps` and `criteria`.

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

For an item type, `init` has `body`, and `state` when the host restores an earlier input. `state` and `submit` carry an input that is valid against `schemas.input`.

## Rules

1. The answer stays on the server until the learner submits. The frame gets it only in `show_feedback`.
2. The view fits a screen of 360 CSS pixels, or reports its width in `resize` for a sideways scroll.
3. The frame makes no network request. It loads files only from the plugin folder.
4. A worker grade method gets `{"body", "answer", "input", "context"}` and returns a grade result.

## Fixtures

| Files | Content |
|---|---|
| `fixtures/bodies/*.json` | One body each, valid against `schemas.body` |
| `fixtures/grade/*.json` | `{"body", "answer", "input", "expected_score", "expected_feedback"?}` |

Write a grade fixture for each case that the learner can reach: correct, wrong, empty, and each partial case.

## Checks

`package.manifest_valid`, `package.contract_supported`, `package.files_exist`, `package.license_spdx`, `schemas.valid_2020_12`, `schemas.fixtures_valid`, `grade.fixtures_match`, `frame.ready_3s`, `frame.round_trip`, `frame.no_network`, `frame.fits_360`, and `worker.health` when the plugin has a worker.

## Versions

A breaking change of this contract makes a new major version. The platform supports the current and the previous major version.
A plugin of a new major version can ship a `migrate` function from the previous major body to the new body. The agent runs it through the API.

## Example

The template `templates/item-type` shows a prompt and takes one short text answer.

`plugin.json`:

```json
{
  "id": "template-item",
  "version": "1.0.0",
  "kind": "item-type",
  "contract": "item-type@1",
  "title": "Template item",
  "description": "Shows a prompt and takes one short text answer. Grades by exact match.",
  "license": "Apache-2.0",
  "frame": "frame/index.html",
  "schemas": {
    "body": "schemas/body.schema.json",
    "answer": "schemas/answer.schema.json",
    "input": "schemas/input.schema.json"
  },
  "needs": {
    "devices": [],
    "services": []
  },
  "fixtures": "fixtures",
  "kind_fields": {
    "grade": {
      "recipe": "exact"
    },
    "thresholds": {
      "fail_below": 0.5,
      "pass_at": 1.0
    },
    "self_rated": false
  }
}
```

`fixtures/grade/wrong.json`:

```json
{
  "body": {
    "prompt": "What is the capital of France?"
  },
  "answer": {
    "value": "Paris"
  },
  "input": {
    "value": "Lyon"
  },
  "expected_score": 0.0
}
```
