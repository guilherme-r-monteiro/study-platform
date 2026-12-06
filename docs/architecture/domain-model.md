# Domain model

This document defines the learning path concept and the data model that all learning paths share.

## 1. Learning path

A learning path is what the learner wants to learn, for example "PSCPP 2027". The platform has no knowledge of the subject: the learning path supplies it as data.

A learning path is a folder in the blueprint format ([learning-path-blueprint.md](learning-path-blueprint.md)). It has:

- a **manifest** (`path.toml`) with the identity, languages, goal, enabled catalog parts and plan parameters;
- the **blueprint files**: sources, topics, outline, item bank, tests, glossary;
- one **database** (SQLite) with all study data of the learning path (see [ADR 0003](../decisions/0003-one-database-per-learning-path.md));
- a **corpus folder** with source files, outside git when the files have copyright or personal data.

A **workspace** is a folder that contains learning paths. A small registry file (`workspace.toml`) lists the learning paths and the active one.

```text
workspace/
  workspace.toml
  paths/
    pscpp/
      path.toml              -> points to desempenho/desempenho.sqlite, fontes/, bibliografia_ppt/, audio folders
      sources.toml
      topics.toml
    <other-path>/
      path.toml
      sources.toml
      topics.toml
      items/
      corpus/
      data/path.sqlite
```

The manifest is validated with a schema at load time. An invalid manifest stops the load with a typed error that names the field. The PSCPP manifest names the existing database path and the PSCPP catalog parts. The PSCPP data stays where it is.

## 2. Content: corpus, source, unit, passage

```mermaid
flowchart TB
    corpus[Corpus folder] --> source[Source]
    source --> unit[Unit: chapter or section]
    unit --> passage[Passage]
    outline[Outline node] -.-> unit
    topic[Topic] --> unit
```

| Entity | Meaning | Rule |
|---|---|---|
| Source | One document: book, law, lesson, word list, transcript | Has a stable text id (`TUG`, `es-a1-vocab`) and a language |
| Unit | A chapter or a section of a source | Tree: a unit can have a parent unit. The leaf unit is the unit of knowledge |
| Passage | A paragraph, a sentence, or a word entry inside a unit | Ordered; holds text and optional HTML |
| Outline node | One item of an official outline (exam syllabus, CEFR descriptor) | Optional. Links to units with a weight |
| Topic | A group of units that the plan schedules as one review | A unit can belong to more than one topic |

The **leaf unit** is the axis of the model. Items, attempts, recordings, reading time and review cycles all link to units. This is the same rule as the current platform, where `biblio_secao` is the axis (`docs/plataforma/MODELO_dados.md` §1).

Links that come from a guess (cosine, BM25) keep their origin and score. A link that the learner confirms wins over a guessed link.

## 3. Items and attempts

An **item** is something the learner answers. Each item has a kind, an origin and links to units. The item kinds and their deterministic grading rules are in [learning-path-blueprint.md](learning-path-blueprint.md) §2. No kind needs an LLM: open answers (`free_recall`, `speaking`) are self-rated by the learner against a reference answer (see [ADR 0009](../decisions/0009-deterministic-grading-and-self-rating.md)).

| Item origin | Meaning | PSCPP value |
|---|---|---|
| `course` | Imported from an external course or past exam | `SP` |
| `setup` | Written during setup of the learning path | `IA` |
| `learner` | Written by the learner in the platform | none today |
| `derived` | Made by a platform plugin from content (cloze from a passage, audio clip from a recording) | audio cards |

An **attempt** is one answer to an item. It records the time, the session, the context, the response, the score (0 to 1), the self-rating (1 to 4, when the kind asks for one) and the seconds spent.

The attempt **context** keeps the PSCPP rule that only practice tests count for performance:

| Context | Counts for performance | Counts for scheduling |
|---|---|---|
| `test` | yes | yes |
| `practice` | no | yes |
| `review` | no | yes |

An item that the learner disputes goes to `item_dispute`. A disputed item is out of every performance and scheduling calculation until the learner restores it. This is the current `questao_invalida` and `questao_feedback` behavior.

## 4. Sessions and activity

A **session** is a measured period of study. It records start, end, active seconds, kind (`study`, `review`, `reading`, `test`, `listening`, `manual`), the topic when there is one, and the planned minutes when the plan proposed it.

**Activity** is one view over all events that touch a unit: reading time, recording, attempt, review rating, completed review cycle. The current `atividade` view (`pscpp/vistas/atividade.sql`) is the model. Unit state (exposure, last contact, level) is derived from activity and is never typed by hand.

## 5. Media

Media are audio recordings that the learner makes or imports. A recording links to a unit or a topic directly (recorded on top of a unit) or by a guess from its transcript. Transcription is local (faster-whisper) and never done by an LLM. A clip is a reference (recording, start, end). The platform never cuts or rewrites audio files.

## 6. Generic schema

The tables below are the shared schema. Every learning path database has them. English names apply to new tables only; existing PSCPP tables keep their names (see [ADR 0005](../decisions/0005-english-for-code-and-docs.md) and [pscpp-mapping-and-migration.md](pscpp-mapping-and-migration.md)).

```mermaid
erDiagram
    source ||--o{ unit : contains
    unit ||--o{ unit : parent
    unit ||--o{ passage : contains
    topic ||--o{ topic_unit : groups
    unit ||--o{ topic_unit : in
    item ||--o{ item_unit : covers
    unit ||--o{ item_unit : covered_by
    item ||--o| item_schedule : scheduled_by
    item ||--o{ attempt : answered_by
    session ||--o{ attempt : contains
    topic ||--o{ cycle_event : reviewed_by
    session ||--o{ cycle_event : closes
    session ||--o{ reading : contains
    unit ||--o{ reading : read
    practice_test ||--o{ practice_test_item : lists
    item ||--o{ practice_test_item : in
    recording ||--o{ recording_unit : covers
    unit ||--o{ recording_unit : covered_by
```

| Table | Main columns |
|---|---|
| `path_meta` | `key`, `value` |
| `source` | `id`, `title`, `kind`, `language`, `path`, `reference`, `meta_json` |
| `unit` | `id`, `source_id`, `parent_id`, `kind`, `title`, `ordinal`, `label`, `char_count` |
| `passage` | `id`, `unit_id`, `ordinal`, `text`, `html`, `is_heading` |
| `outline_node`, `outline_unit` | outline tree; `weight` per unit link |
| `topic` | `id`, `title`, `kind`, `weight_override`, `origin` |
| `topic_unit` | `topic_id`, `unit_id`, `link_origin`, `score` |
| `item` | `id` (text), `kind`, `origin`, `body_json`, `answer_json`, `explanation`, `source_id`, `status`, `created_at` |
| `item_unit` | `item_id`, `unit_id`, `rank`, `score`, `link_origin` |
| `item_dispute` | `item_id`, `reason`, `created_at`, `processed_at`, `action`, `excluded` |
| `item_schedule` | `item_id` (primary key), `fsrs_json`, `due`, `stability`, `difficulty`, `reps`, `last_review` |
| `attempt` | `id` (text), `item_id`, `session_id`, `at`, `context`, `response_json`, `score`, `rating`, `seconds` |
| `session` | `id`, `kind`, `topic_id`, `started_at`, `ended_at`, `active_seconds`, `planned_minutes` |
| `cycle_event` | `id`, `topic_id`, `at`, `session_id`, `recall`, `rating`, `implicit` |
| `reading` | `id`, `unit_id`, `session_id`, `at`, `seconds` |
| `practice_test`, `practice_test_item` | test definition, origin, ordered items |
| `recording`, `transcript`, `recording_window`, `recording_unit` | audio and its links |
| `time_budget`, `plan_snapshot` | see [study-plan.md](study-plan.md) |
| `param` | `key`, `value_json`, `changed_at` (same role as `parametro`) |

Enumerated columns (`kind`, `origin`, `context`, `link_origin`, `status`) are Python `StrEnum` types in code and `CHECK` constraints in SQL.

`body_json` and `answer_json` hold the kind-specific shape. Each item kind has one schema (Pydantic model) that validates them at the boundary. This keeps one `item` table for all kinds and keeps validation strict.
