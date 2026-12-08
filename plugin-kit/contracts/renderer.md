# Contract: renderer, version 1 (`renderer@1`)

## Purpose

A renderer shows one fenced block language in the rich text of Organon, for example `abc` music notation.
The core renders Markdown, math, code and tables in the page. A fenced block of another language goes to the renderer of that language, in a frame. A block without a renderer shows as code.

## Manifest fields of the kind (`kind_fields`)

| Field | Content | Rule |
|---|---|---|
| `languages` | Fence info strings, for example `["abc"]` | At least one; letters, digits and `_+.-` only |

The manifest also needs `frame`. `schemas` is `{}`.

## Schemas

The block is `$defs/block` of [messages.schema.json](messages.schema.json): `{"language", "source"}`.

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

For a renderer, `init` has `block` and `theme`. The frame sends `resize` after each render, and `error` with the code `unsupported_language` or `bad_source` when it cannot render the block.

## How a fence reaches a renderer

1. The renderer is enabled for the active path and its state is `confirmed`. The web interface reads the list with `get_renderers`.
2. When two renderers take one language, the one enabled last wins.
3. `math`, an empty info string and the languages of highlight.js stay in the page. A renderer cannot take them.
4. The frame mounts when the block enters the screen. The first `resize` after `init` ends the load.
5. An `error` message, or no `ready` within 3 s, replaces the frame with the source as code and the note "Renderer error: <message>".

## Rules

1. The frame renders only from the block text. It makes no network request.
2. The rendered view fits a screen of 360 CSS pixels, or reports its width in `resize`.

## Fixtures

`fixtures/blocks/*.json`, each `{"language", "source"}`.

## Checks

`package.manifest_valid`, `package.contract_supported`, `package.files_exist`, `package.license_spdx`, `frame.ready_3s`, `frame.round_trip`, `frame.no_network`, `frame.fits_360`.

## Versions

A breaking change of this contract makes a new major version. The platform supports the current and the previous major version.
A plugin of a new major version can ship a `migrate` function from the previous major body to the new body. The agent runs it through the API.

## Example

The template `templates/renderer` shows the text of an `upper` block in upper case.

`plugin.json`:

```json
{
  "id": "template-renderer",
  "version": "1.0.0",
  "kind": "renderer",
  "contract": "renderer@1",
  "title": "Template upper-case renderer",
  "description": "Shows the text of an upper fenced block in upper case.",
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
      "upper"
    ]
  }
}
```

`fixtures/blocks/greeting.json`:

```json
{
  "language": "upper",
  "source": "Good morning"
}
```
