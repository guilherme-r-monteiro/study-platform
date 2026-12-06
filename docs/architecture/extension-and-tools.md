# Extension points and setup tools

Two goals drive this part:

1. A new platform feature must be easy to add, once, for all learning paths.
2. Claude must set up a new learning path through the blueprint without friction. Claude has no other role.

## 1. One operation registry

Every business operation is one Python function in `services/`, with a typed input model and a typed output model (Pydantic). A small registry lists the operations. The CLI and the HTTP API are generated from the registry. The MCP server is generated from the **setup group** of the registry only.

```mermaid
flowchart TB
    op[Operation: function + input model + output model] --> reg[Operation registry]
    reg --> cli[CLI: all operations]
    reg --> http[HTTP API: all operations]
    reg --> mcp[MCP server: setup operations only]
    ui[Web UI: study, review, tests, progress] --> http
    claude[Claude: setup only] --> mcp
```

To add a feature, a contributor writes one operation and its tests. Screens that need a special layout keep their own routes, and these routes also call the services.

See [ADR 0002](../decisions/0002-tool-interface-for-claude.md) for the choice of the setup tool surface.

### Operation metadata

| Field | Use |
|---|---|
| `name` | Stable dotted name, for example `path.validate` |
| `group` | `setup` or `study`; only `setup` operations are exposed to Claude |
| `input_model`, `output_model` | Validation at the boundary; JSON schema for MCP |
| `effect` | `read`, `write` or `long_running` |
| `summary` | One sentence for the MCP tool description and CLI help |

A `long_running` operation (ingest, transcription, linking) starts a job and returns a job id. `job.status` reads its progress. The current transcriber already runs as a background process with batches (`pscpp/transcritor.py`); jobs generalize that.

## 2. Setup tools for Claude

The setup tools follow the setup steps of [learning-path-blueprint.md](learning-path-blueprint.md) §5.

| Operation | Effect | Use in setup |
|---|---|---|
| `catalog.list` | read | Built-in ingestors, item kinds, builders, derivers, linkers and modifiers, with their option schemas |
| `blueprint.schema` | read | JSON Schema of each blueprint file |
| `path.list`, `path.describe` | read | Existing learning paths and their state |
| `path.init` | write | New learning-path folder from the template |
| `corpus.ingest` | long_running | Ingest sources; `dry_run` gives units without a database write |
| `unit.tree`, `unit.read`, `corpus.search` | read | Check the structure; read units; find passages for items and topics |
| `path.validate` | read | Validation report of the folder |
| `path.apply` | write | Create or update the database from the blueprint; summary of rows added, changed and retired |
| `path.activate` | write | Make the learning path visible in the platform |
| `job.status` | read | Progress of a long-running operation |

Rules for the setup tools:

- **Files are the input.** Claude writes blueprint files in the learning-path folder with its normal file tools. The setup tools read, check and apply them. No setup tool writes learner data.
- **No delete.** No operation deletes a source file, an audio file, an attempt or a cycle event. A removed blueprint entry is retired.
- **No study operations.** The MCP server does not expose sessions, reviews, grading, plan or progress operations. The learner uses the web UI for these.
- Output is JSON. `unit.read` returns one unit. `corpus.search` returns short passages with ids and selectors.

### Setup skill

One Claude Code skill, `new-learning-path`, holds the setup workflow: ask the learner for the goal and the material, write the blueprint, validate, apply, activate. The same skill extends an existing learning path (more sources or items) by editing its blueprint and applying it again.

The current PSCPP skill `simulado` generates and verifies questions in the PSCPP exam style. In the new structure, generating items for a learning path is a setup action: the skill writes items into the blueprint item bank, and `path.apply` loads them.

## 3. Platform plugins (catalog parts)

A plugin adds behavior to the platform behind a small typed protocol. Each plugin is an entry of the catalog, available to every learning path. External plugins register through the Python entry point group `study.plugins`. A blueprint enables catalog entries by name.

| Protocol | Method | Built-in entries | Entries that come from PSCPP |
|---|---|---|---|
| `SourceIngestor` | path → source, units, passages | `markdown`, `plain_text`, `pdf_text`, `html`, `word_list`, `pptx` | PowerPoint with read-state colors, two-column PDF with OCR |
| `ItemKind` | body and answer schema, `grade(item, response)`, rating map | ten kinds (blueprint §2) | none new |
| `Deriver` | units or recordings → `derived` items | `cloze_from_passages`, `flashcards_from_word_list`, `audio_clips_from_recordings` | audio clips (R4) |
| `Linker` | items or recordings → units with score | `bm25`, `embedding`, `glossary_expansion` | glossary EN↔PT |
| `TopicBuilder` | units → topics | `explicit`, `by_chapter`, `by_size` | topic spreadsheet import |
| `IntervalModifier` | factor on the next cycle interval | none | class difficulty (Rasch) |
| `PriorityModifier` | factor on topic priority | `outline_weight`, `recency_weight` | "Matéria Nova" weight |
| `HistoryImporter` | external history → attempts and cycles | `csv` | spreadsheets "Base Simulados" and "Giro de Tópicos" |
| `WordLookup` | term in a passage → glossary entry | `glossary_csv` | none |

Rules:

- A protocol method gets typed inputs and returns new objects. It does not write to the database. The service that calls it writes.
- A plugin raises typed domain errors. The service translates them at the boundary.
- No plugin calls an LLM.
- Every plugin has unit tests with fixture files. No test needs a running server.

## 4. Package layout (target)

```text
study/
  domain/       types, enums, typed errors
  store/        connection, migrations, repositories (all SQL here)
  blueprint/    schemas, loader, validator, apply
  engine/       fsrs scheduling, cycles, activity, unit state, performance
  planner/      time budget, estimates, adaptation, day fill
  plugins/      protocols and catalog entries
  services/     operations (one module per group) and the registry
  cli/          CLI generated from the registry
  mcp/          MCP server generated from the setup group
  web/          FastAPI app, screens, static files
paths/
  pscpp/        PSCPP blueprint that points to the existing data
tests/
```

The current `pscpp/` package stays in place and keeps working until each part moves (see [pscpp-mapping-and-migration.md](pscpp-mapping-and-migration.md)).
