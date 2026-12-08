# Contract: ingestor, version 1 (`ingestor@1`)

## Purpose

An ingestor reads one source format into a unit tree with passages, figures and warnings.
The corpus pipeline runs the ingestor in a worker process, then the shared steps: size rules, passage ids and the index.

## Manifest fields of the kind (`kind_fields`)

| Field | Content | Rule |
|---|---|---|
| `file_types` | `{"extensions": [".txt"], "media_types": ["text/plain"]}` | At least one extension |

The manifest also needs `worker`. `schemas` is `{}`.

## Schemas

Each output line is valid against [ingestor-output.schema.json](ingestor-output.schema.json):

| Kind | Fields |
|---|---|
| `unit` | `ref`, `parent_ref` (null for a root), `ordinal`, `title`, `structure_origin`, `locator_start`, `locator_end` |
| `passage` | `unit_ref`, `ordinal`, `text`, `locator`, `ocr` |
| `figure` | `unit_ref`, `file`, `page`, `region` (`[x0, y0, x1, y1]`), `caption` |
| `warning` | `code`, `message`, `locator` |

Locators: a document `{"page", "page_label", "char_start", "char_end"}`; media `{"start_s", "end_s"}`; EPUB `{"spine", "char_start", "char_end"}`; HTML `{"heading_path", "char_start", "char_end"}`; text `{"line_start", "line_end"}`.

## Messages

The worker protocol is in [worker-messages.schema.json](worker-messages.schema.json). The host writes one JSON request per line on standard input and reads one JSON reply per line on standard output.

| Message | Content |
|---|---|
| Request | `{"id", "method", "params"}` |
| Reply | `{"id", "result"}` or `{"id", "error": {"code", "message"}}` |
| Progress | `{"id", "progress": {"done", "total"}}`, optional, before the reply. A larger `done` starts the time limit again; one call never takes more than 12 hours. Send it with `report_progress(done, total)` |
| `health` | Params `{}`; result `{"status": "ok"}`. The library answers it |
| `ingest` | Params `{"raw_path", "source", "params", "out_path"}`; result `{"lines": n, "ingestor_version"}` |

## Rules

1. The worker file defines the function `INGEST(params)`, which returns the list of output lines, and calls `register('ingest', INGEST)` from `organon_worker` (`lib/organon_worker.py`, copied next to `worker/main.py`).
2. A later `register` of the same method replaces the earlier one. The loop starts after the worker file has run to its end, so do not call `run()` yourself.
3. The library writes the lines of `INGEST` to `out_path` as JSON lines and replies `{"lines": n, "ingestor_version"}`; `ingestor_version` is the `version` of `plugin.json`.
4. A passage never crosses a leaf unit: each passage names a unit that has no child unit.
5. Text is Markdown, with LaTeX math and tables.
6. The raw file is read only. The worker gets a clean environment and the plugin folder as its working folder. Do not print on standard output: the library sends `print` output to standard error.

## Fixtures

`fixtures/files/<name>` and `fixtures/expected/<name>.json`, with `{"leaf_count", "leaf_titles", "passage_count"}`.

## Checks

`package.manifest_valid`, `package.contract_supported`, `package.files_exist`, `package.license_spdx`, `ingestor.fixtures_match`, `ingestor.output_valid`, `ingestor.passage_in_leaf`, `worker.health`.

## Versions

A breaking change of this contract makes a new major version. The platform supports the current and the previous major version.
A plugin of a new major version can ship a `migrate` function from the previous major body to the new body. The agent runs it through the API.

## Example

The template `templates/ingestor` reads `.txt` files. A line that starts with `= ` starts a unit; each paragraph is a passage.

`plugin.json`:

```json
{
  "id": "template-ingestor",
  "version": "1.0.0",
  "kind": "ingestor",
  "contract": "ingestor@1",
  "title": "Template text ingestor",
  "description": "Reads .txt files. A line that starts with '= ' starts a unit; paragraphs become passages.",
  "license": "Apache-2.0",
  "worker": "worker/main.py",
  "schemas": {},
  "needs": {
    "devices": [],
    "services": []
  },
  "fixtures": "fixtures",
  "kind_fields": {
    "file_types": {
      "extensions": [
        ".txt"
      ],
      "media_types": [
        "text/plain"
      ]
    }
  }
}
```

`fixtures/expected/weather.txt.json`:

```json
{
  "leaf_count": 2,
  "leaf_titles": [
    "Wind",
    "Tide"
  ],
  "passage_count": 3
}
```

The end of `worker/main.py`:

```python
register("ingest", INGEST)
```
