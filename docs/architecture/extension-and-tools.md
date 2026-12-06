# Extension points and the tool surface for Claude

Two goals drive this part:

1. A new feature must be easy to add, by the learner with Claude's help.
2. Claude must use the platform without friction: read data, add content, generate and grade items, and adjust the plan.

## 1. One operation registry, three surfaces

Every business operation is one Python function in `services/`, with a typed input model and a typed output model (Pydantic). A small registry lists the operations. The CLI, the MCP server and the HTTP API are generated from the registry.

```mermaid
flowchart LR
    op[Operation: function + input model + output model] --> reg[Operation registry]
    reg --> cli[CLI: study op-name --json]
    reg --> mcp[MCP server: one tool per operation]
    reg --> http[HTTP API: POST /api/ops/op-name]
    ui[Web UI] --> http
    claude[Claude] --> mcp
    claude --> cli
```

To add a feature, a contributor writes one operation and its tests. The feature is then available in the CLI, in the MCP server and in the HTTP API. Screens that need a special layout keep their own routes, and these routes also call the services.

See [ADR 0002](../decisions/0002-tool-interface-for-claude.md) for the choice of CLI plus MCP.

### Operation metadata

| Field | Use |
|---|---|
| `name` | Stable dotted name, for example `plan.today` |
| `input_model`, `output_model` | Validation at the boundary; JSON schema for MCP |
| `effect` | `read`, `write` or `long_running` |
| `summary` | One sentence for the MCP tool description and CLI help |

A `long_running` operation (ingest, transcription, linking) starts a job and returns a job id. `job.status` reads its progress. The current transcriber already runs as a background process with batches (`pscpp/transcritor.py`); jobs generalize that.

## 2. Tool catalog for Claude

First version of the catalog. Names are operation names; the MCP tool name replaces the dot with an underscore.

| Group | Operations | Effect |
|---|---|---|
| Subject | `subject.list`, `subject.create`, `subject.use`, `subject.describe` | read, write |
| Corpus | `corpus.ingest`, `corpus.search`, `unit.read`, `unit.tree` | long_running, read |
| Topics | `topic.list`, `topic.create`, `topic.link_units` | read, write |
| Items | `item.create_batch`, `item.list`, `item.get`, `dispute.pending`, `dispute.resolve` | read, write |
| Review | `review.next`, `review.answer` | read, write |
| Tests | `test.create`, `test.list`, `test.results` | read, write |
| Grading | `grade.pending`, `grade.submit` | read, write |
| Plan | `plan.today`, `plan.project`, `budget.get`, `budget.set`, `session.log_manual` | read, write |
| Performance | `performance.tree`, `performance.series`, `activity.recent`, `unit.state` | read |
| Media | `recording.list`, `recording.search`, `transcription.status` | read |
| Data | `query.readonly`, `param.get`, `param.set` | read, write |

Rules for the catalog:

- **No delete of sources, recordings or history.** No operation deletes a source file, an audio file, an attempt or a cycle event. Retire and exclude are flags.
- **`query.readonly`** opens the database with `mode=ro` and rejects any statement that is not a single `SELECT`. It lets Claude answer analysis questions without a new operation for each question.
- **`item.create_batch`** requires the origin, the linked units and a verification flag. Items from Claude stay `draft` until a verification step sets `approved`. This keeps the current blind-verification rule of the `simulado` skill.
- **`review.next` and `review.answer`** let Claude quiz the learner in a chat. The answers go to the same `attempt` table with the same scheduling.
- **`grade.submit`** writes the grade, the feedback and the rubric version for one pending attempt. The platform never calls an LLM itself.
- Output is JSON. Long text (a unit) is returned whole for one unit only. Search returns short passages with ids.

### Skills

Claude Code skills stay the place for multi-step workflows. They call the tools. Planned skills:

| Skill | Workflow |
|---|---|
| `generate-items` (generalizes `simulado`) | Process the dispute queue, select units, generate items in the style of the subject, verify blind, `item.create_batch` |
| `grade-pending` | Read `grade.pending`, compare each answer with the linked passages, `grade.submit` |
| `study-plan` | Read `plan.project` and performance, explain priorities, adjust budget or parameters with the learner |
| `new-subject` | Create a subject, choose plugins, ingest the corpus, build topics |

## 3. Plugins

A plugin adds subject-specific behavior behind a small typed protocol. Built-in plugins live in the package. External plugins register through the Python entry point group `study.plugins`. The manifest enables plugins by name.

| Protocol | Method | Built-in plugins | PSCPP plugin |
|---|---|---|---|
| `SourceIngestor` | path → source, units, passages | `markdown`, `plain_text`, `pdf_text`, `word_list` | PPT with read-state colors, PDF with two columns and OCR, catalog |
| `ItemKind` | body and answer schema, `grade(item, response)`, rating map | `mcq`, `true_false`, `cloze`, `flashcard`, `free_text`, `listening`, `speaking`, `audio_clip` | none new |
| `Linker` | items or recordings → units with score | `bm25`, `embedding` | glossary expansion EN↔PT |
| `TopicBuilder` | units → topics | `by_chapter`, `by_size` | import of the topic spreadsheet |
| `IntervalModifier` | factor on the next cycle interval | none | class difficulty (Rasch) |
| `PriorityModifier` | factor on topic priority | none | "Matéria Nova" weight |
| `HistoryImporter` | external history → attempts and cycles | `csv` | spreadsheet "Base Simulados" and "Giro de Tópicos" |
| `WordLookup` | word in a passage → glossary entry | `glossary_csv` | glossary EN↔PT |

Rules:

- A protocol method gets typed inputs and returns new objects. It does not write to the database. The service that calls it writes.
- A plugin raises typed domain errors. The service translates them at the boundary.
- Every plugin has unit tests with fixture files. No test needs a running server.

## 4. Package layout (target)

```text
study/
  domain/       types, enums, typed errors
  store/        connection, migrations, repositories (all SQL here)
  engine/       fsrs scheduling, cycles, activity, unit state, performance
  planner/      time budget, estimates, adaptation, day fill
  plugins/      protocols and built-in plugins
  services/     operations (one module per group) and the registry
  cli/          CLI generated from the registry
  mcp/          MCP server generated from the registry
  web/          FastAPI app, screens, static files
subjects/
  pscpp/        PSCPP plugin: current pscpp/ code moves here step by step
tests/
```

The current `pscpp/` package stays in place and keeps working until each part moves (see [pscpp-mapping-and-migration.md](pscpp-mapping-and-migration.md)).
