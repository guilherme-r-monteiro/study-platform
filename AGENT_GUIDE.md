# Organon agent guide

This guide is for any agent. The agent reads and writes through the HTTP API of the local server. The agent does not need a language model of the platform.

## Find the server

1. Read the port from the learner. The server listens on `http://127.0.0.1:<port>`.
2. Send `GET /api/v1/health`. The answer `{"status": "ok"}` means the server runs.
3. Send `GET /api/v1/openapi.json` to read every operation, its input and its output.
4. Call an operation with `POST /api/v1/<operation>` and a JSON body. Every operation uses this rule.
5. Read an error from the body `{"errors": [{"field": "...", "code": "...", "message": "..."}]}`. The status is 404 for an unknown id, 409 for a conflict and 422 for an input that is not valid.
6. A long task answers with a `job_id`. Call `get_job` until `state` is `done` or `failed`.
7. A shell agent can run `organon api <operation> --json '<body>'`. It prints the same JSON. It returns when the jobs that it starts have ended.

```json
{"job_id": "j-1a2b3c4d5e6f"}
```

## Collect a corpus

1. Call `create_subject` with a title and a language.
2. Call `add_source` for each file or URL. Keep the `job_id` of the answer.
3. Call `get_job` until the job is `done`.
4. Call `get_ingest_report` for each source. Read the warnings.
5. Call `edit_structure` to split, merge, rename or move units when the report shows a wrong structure.

`create_subject`:

```json
{"title": "Spanish", "language": "es"}
```

`add_source`:

```json
{"subject_id": "s-1a2b3c4d", "file_path": "/data/book.md", "type": "text", "language": "es", "title": "Book"}
```

`get_job`:

```json
{"job_id": "j-1a2b3c4d5e6f"}
```

`get_ingest_report`:

```json
{"subject_id": "s-1a2b3c4d", "source_id": "src-1a2b3c4d"}
```

`edit_structure`:

```json
{"subject_id": "s-1a2b3c4d", "op": "rename", "args": {"unit_id": "u-1", "title": "Chapter 1"}, "reason": "The title was cut."}
```

## Design a path

1. Call `get_outline` to read the unit tree.
2. Call `get_unit` with the format `passages` for each unit that the path can hold.
3. Call `put_unit_card` for a unit that has no card. Cite exact quotes.
4. Call `related_units` and `search` to find units that belong together.
5. Call `get_path_schema` to read the document schema.
6. Call `put_path` with a document that follows the schema. Send `base_version` when you change a path.

`get_outline`:

```json
{"subject_id": "s-1a2b3c4d", "depth": 3, "with_cards": true}
```

`get_unit`:

```json
{"subject_id": "s-1a2b3c4d", "unit_id": "u-1", "format": "passages"}
```

`put_unit_card`:

```json
{"subject_id": "s-1a2b3c4d", "unit_id": "u-1", "summary": "A short summary.", "key_terms": [{"term": "hidalgo", "definition": null}], "prerequisites": [], "citations": [{"passage_id": "p-1", "quote": "exact words of the passage"}]}
```

`related_units`:

```json
{"subject_id": "s-1a2b3c4d", "unit_id": "u-1", "k": 5}
```

`search`:

```json
{"subject_id": "s-1a2b3c4d", "query": "where the hidalgo lived", "k": 8}
```

`get_path_schema`:

```json
{"version": 1}
```

`put_path`:

```json
{"subject_id": "s-1a2b3c4d", "document": {"schema_version": 1, "id": "spanish-travel", "title": "Spanish", "goal": "travel", "time_target": {"valid_from": "2026-12-01", "minutes": {"mon": 30, "tue": 30, "wed": 30, "thu": 30, "fri": 30, "sat": 30, "sun": 30}}, "units": ["u-1", "u-2"]}}
```

## Write material

1. Call `get_item_types` to read the item types that the path allows.
2. Call `get_unit` with the format `passages` and read the full leaf unit.
3. Call `verify_citation` for each quote before you use it.
4. Call `add_items` with items that have citations. Cite the passage of each item.
5. Call `put_narration` to add the text that the platform reads aloud.

`get_item_types`:

```json
{"subject_id": "s-1a2b3c4d", "path_id": "spanish-travel"}
```

`verify_citation`:

```json
{"subject_id": "s-1a2b3c4d", "passage_id": "p-1", "quote": "En un lugar de la Mancha"}
```

`add_items`:

```json
{"subject_id": "s-1a2b3c4d", "path_id": "spanish-travel", "items": [{"type": "choice@1", "unit_id": "u-1", "body": {"prompt": "Where did the hidalgo live?", "options": ["Castilla", "La Mancha"]}, "answer": {"correct": [1]}, "citations": [{"passage_id": "p-1", "quote": "En un lugar de la Mancha"}]}]}
```

`put_narration`:

```json
{"subject_id": "s-1a2b3c4d", "item_id": "i-1", "text": "Where did the hidalgo live?"}
```

## Continue later

1. Call `get_records_since` with the time of your last visit. Read the new inputs, flags and changes.
2. Call `get_subject_record` to read the sources, the unit counts and the paths.
3. Call `get_learner_record` to read the goal, the inputs, the progress, the review states and the study time. Use `next_cursor` to read the next page of inputs.
4. Call `list_flags` and `handle_flag` for each open flag.
5. Call `get_weak_points` and write new items on the units of the weakest items with `add_items`. The learner sees them in the next prepared session.
6. Call `get_review_queue` to read the rubric inputs that have a self-grade and no agent grade. Read each file at its `url`. Call `put_agent_grade` with one level index for each criterion and a comment. The agent grade never changes the review schedule.

`get_records_since`:

```json
{"subject_id": "s-1a2b3c4d", "path_id": "spanish-travel", "since": "2026-12-10T00:00:00-03:00", "limit": 200, "cursor": null}
```

`get_subject_record`:

```json
{"subject_id": "s-1a2b3c4d"}
```

`get_learner_record`:

```json
{"subject_id": "s-1a2b3c4d", "path_id": "spanish-travel", "limit": 200, "cursor": null}
```

`list_flags`:

```json
{"subject_id": "s-1a2b3c4d", "path_id": "spanish-travel", "state": "open"}
```

`handle_flag`:

```json
{"subject_id": "s-1a2b3c4d", "flag_id": "f-1a2b3c4d5e6f", "action": "fixed", "note": "The prompt was changed."}
```

`get_weak_points`:

```json
{"subject_id": "s-1a2b3c4d", "path_id": "spanish-travel", "limit": 5}
```

## Add a tool

1. Run `organon plugin new --kind <kind> --id <plugin-id>` to make a plugin folder.
2. Write the plugin in that folder.
3. Run `organon plugin check <folder>` until every check passes.
4. Call `install_plugin` with the folder.
5. A plugin with a server part waits for the learner. The learner confirms the server part in the plugin screen ([decision 0016](docs/decisions/0016-plugin-isolation.md)). Do not try to confirm it.
6. Call `enable_plugin` for a path after the plugin is confirmed.
7. Call `list_plugins` to read the state of each plugin.

`install_plugin`:

```json
{"source_path": "/work/my-plugin"}
```

`enable_plugin`:

```json
{"subject_id": "s-1a2b3c4d", "path_id": "spanish-travel", "plugin_id": "my-plugin", "major": 1}
```

`list_plugins`:

```json
{"subject_id": "s-1a2b3c4d"}
```

## Rules

- Cite passages with exact quotes. Call `verify_citation` first.
- Read a full leaf unit before you write items on it.
- Never write outside the API. Never edit the files of the data folder.
- Never change the raw corpus. Use `edit_structure` for the unit tree.
- Never write through the private network. Write operations come from the local machine only.

## Operations used

- `add_items`
- `add_source`
- `create_subject`
- `edit_structure`
- `enable_plugin`
- `get_ingest_report`
- `get_item_types`
- `get_job`
- `get_learner_record`
- `get_outline`
- `get_path_schema`
- `get_records_since`
- `get_review_queue`
- `get_subject_record`
- `get_unit`
- `get_weak_points`
- `handle_flag`
- `install_plugin`
- `list_flags`
- `list_plugins`
- `put_agent_grade`
- `put_narration`
- `put_path`
- `put_unit_card`
- `related_units`
- `search`
- `verify_citation`
