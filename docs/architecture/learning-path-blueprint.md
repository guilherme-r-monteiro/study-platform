# Learning-path blueprint

The blueprint is the contract between the platform and a learning path. A learning path is a folder of files in this format. The platform validates the folder and applies it to the database of the learning path. After that, the platform runs all study with no LLM.

A new learning path needs no platform change. If a learning path needs behavior that the format cannot express, that behavior is a platform plugin (see section 8). The plugin is added once and is then available to all learning paths.

## 1. Package layout

```text
paths/<path-id>/
  path.toml              manifest: identity, goal, languages, plugins from the catalog, plan parameters
  sources.toml           list of sources and how to ingest each one
  corpus/                source files (outside git when they have copyright or personal data)
  topics.toml            topics as selectors over units, or a topic-builder rule
  outline.toml           optional: outline tree with weights and unit selectors
  items/*.jsonl          item bank: one item per line
  tests/*.toml           optional: practice test definitions
  glossary.csv           optional: term pairs for search expansion and word lookup
  README.md              short human description of the learning path
  data/path.sqlite       created by the platform; never written by hand
```

Every file except `data/` is text, so a blueprint can be kept in git, reviewed in a diff, and shared.

## 2. Files and their contract

Each file has a JSON Schema in the platform (`study/blueprint/schema/`). The schema files are the formal contract. The table gives the content.

| File | Required | Content |
|---|---|---|
| `path.toml` | yes | `blueprint_version`, `id`, `title`, `learner_language`, `content_languages`, optional `goal` (`label`, `target_date`), enabled plugins by name, `[plan]` parameters (review scale, exposure threshold, defaults for the time model) |
| `sources.toml` | yes | One entry per source: stable `id`, `title`, `language`, `path` (file or folder), `ingestor` (name from the catalog), ingestor options, optional `reference` |
| `topics.toml` | yes | Either explicit topics (`id`, `title`, `units` as selectors) or one `builder` rule (`by_chapter`, `by_size` with a size) |
| `outline.toml` | no | Tree of nodes (`id`, `title`, `weight`, `units` as selectors). Gives weights for priority and performance |
| `items/*.jsonl` | no | One JSON object per line: stable `id`, `kind`, `origin`, `units` (selectors), `body`, `answer`, optional `explanation`, `tags` |
| `tests/*.toml` | no | `id`, `title`, `origin`, either a fixed list of item ids or a rule (`count`, `kinds`, `topics`, `seed`) |
| `glossary.csv` | no | `term`, `language`, `equivalent`, `equivalent_language`, `note` |

### Unit selectors

Topics, outline nodes and items point to units with selectors, not with database ids. Database ids change when a source is ingested again; selectors do not.

| Selector | Example | Matches |
|---|---|---|
| Source | `{ source = "grammar" }` | All units of the source |
| Label | `{ source = "grammar", label = "2.4" }` | The unit with that label |
| Title | `{ source = "grammar", title = "Past tense" }` | The unit with that exact title |
| Range | `{ source = "grammar", from = "2.4", to = "2.6" }` | Units from label to label, in order |

The platform resolves each selector at apply time. A selector that matches no unit is a validation error.

### Item kinds

Each item kind has one schema for `body` and `answer`, and one deterministic grading rule. No kind needs an LLM.

| Kind | `body` | `answer` | Grading |
|---|---|---|---|
| `mcq` | `prompt`, `options` | `correct` (option key) | Exact |
| `true_false` | `statement` | `value` | Exact |
| `cloze` | `text` with one or more gaps | accepted strings per gap | Exact or fuzzy (normalized edit distance, threshold in `path.toml`) |
| `typed_answer` | `prompt` | list of accepted strings | Exact or fuzzy |
| `ordering` | `prompt`, `elements` | correct order | Exact; partial score by pair order |
| `flashcard` | `front` | `back` | Learner self-rating 1 to 4 |
| `free_recall` | `prompt` | `reference` answer | Learner writes or says the answer, sees the reference, and self-rates 1 to 4 |
| `listening` | `audio` (file reference) | accepted transcriptions | Fuzzy on the typed answer |
| `speaking` | `prompt` | `reference` text | Local transcription of the recording; fuzzy similarity to the reference, then learner self-rating |
| `audio_clip` | `prompt`, `recording`, `start`, `end` | none | Learner self-rating 1 to 4 |

Item origins: `course` (imported from an external course or past exam), `setup` (written during setup), `learner` (written by the learner in the platform), `derived` (made by a platform plugin from content).

## 3. The catalog

A blueprint chooses only from the catalog of built-in parts. The catalog is listed by the setup tool `catalog.list` with the options and schema of each part.

| Part | Built-in entries |
|---|---|
| Ingestors | `markdown`, `plain_text`, `pdf_text` (two columns, OCR when there is no text layer), `html`, `word_list` (CSV), `pptx` |
| Item kinds | the ten kinds of section 2 |
| Topic builders | `explicit`, `by_chapter`, `by_size` |
| Derivers | `cloze_from_passages` (gaps on glossary terms or numbers), `flashcards_from_word_list`, `audio_clips_from_recordings` |
| Linkers | `bm25`, `embedding` (local multilingual model), `glossary_expansion` |
| Plan modifiers | `outline_weight`, `recency_weight` |
| Audio | local transcription (faster-whisper) with the language from `path.toml` |

## 4. Validation

`path.validate` checks the folder and returns a report with one entry per problem: `file`, `line` or key, `rule`, `message`. A blueprint with any error is not applied.

Rules:

1. Every file matches its schema, and `blueprint_version` is supported.
2. Every ingestor, item kind, builder, deriver, linker and modifier named exists in the catalog.
3. Every source path exists and its ingestor can read it.
4. Every selector matches at least one unit (checked after a dry-run ingestion).
5. Every item has a unique id, a known kind, a `body` and an `answer` that match the kind schema, and at least one unit.
6. Every topic has at least one unit. A warning names units that are in no topic.
7. Every test refers to existing items, or its rule can select at least `count` items.
8. Outline weights are positive. A warning names outline nodes with no unit.

## 5. Setup steps

Claude follows these steps with the setup tools. A person can follow the same steps with the CLI.

```mermaid
flowchart TB
    init[1. path.init: folder and manifest] --> src[2. Add sources and corpus files]
    src --> ingest[3. corpus.ingest as a dry run, then unit.tree to check structure]
    ingest --> topics[4. Write topics.toml and optional outline.toml]
    topics --> items[5. Write the item bank in items/*.jsonl]
    items --> tests[6. Optional: tests and glossary]
    tests --> validate[7. path.validate]
    validate -- errors --> src
    validate -- no errors --> apply[8. path.apply]
    apply --> activate[9. path.activate: learner sets a time budget]
```

| Step | Tool | Result |
|---|---|---|
| 1 | `path.init` | Folder with a `path.toml` from the template and empty files |
| 2 | file writes in the path folder | Sources listed in `sources.toml` |
| 3 | `corpus.ingest --dry-run`, `unit.tree`, `unit.read` | Units and passages to check before topics and items |
| 4 | file writes, `unit.tree` | Topics and outline that cover the units |
| 5 | file writes, `corpus.search`, `unit.read` | Item bank linked to units |
| 6 | file writes | Tests and glossary |
| 7 | `path.validate` | Report with no errors |
| 8 | `path.apply` | Database created or updated; a summary of rows added, changed and retired |
| 9 | `path.activate` | The learning path appears in the platform; the learner sets the time budget in the web UI |

## 6. Apply and update rules

`path.apply` is idempotent: the same blueprint applied twice gives the same database.

- Sources, topics, outline nodes, items and tests keep the ids of the blueprint.
- A changed item gets a new version. Attempts and FSRS state stay with the item id.
- An item, topic or test that is no longer in the blueprint is **retired**, not deleted. Its history stays and still counts in past performance.
- A source ingested again replaces its units and passages only when the text changed. Links by selector are resolved again.
- Learner data (attempts, sessions, cycles, reading, recordings, budget) is never changed by `path.apply`.

To extend a learning path later (more sources, more items), Claude edits the blueprint and runs steps 7 and 8 again. That is setup work too.

## 7. What a learning path cannot do

A blueprint cannot add code, a new item kind, a new ingestor or a new rule to the engine. When a learning path needs one of these, the need becomes a platform change: a new catalog entry with tests. After that change, every learning path can use it. This keeps the boundary clear: learning paths are data; the platform is code.

## 8. PSCPP as a learning path

The PSCPP installation becomes a learning path with a blueprint that points to the existing data:

- `path.toml` points to `desempenho/desempenho.sqlite` and enables the PSCPP plugins (PowerPoint read-state colors, class difficulty, spreadsheet history import). These plugins become catalog entries, available to any learning path.
- `sources.toml` lists the sources of `catalogo.json`.
- Topics and items already exist in the database. `path.apply` adopts them; it does not import them again (see [pscpp-mapping-and-migration.md](pscpp-mapping-and-migration.md)).

## 9. Test learning path

The last build step proves the blueprint end to end with a second learning path, Spanish. Claude sets it up only through the setup tools and the blueprint, with no platform change. The test passes when the learner can study it in the web UI: sessions, reviews, a practice test and the progress view. Spanish is a test of the platform, not part of its scope.
