# Data model

Each subject has one SQLite database and one folder of files ([decision 0013](../decisions/0013-one-database-per-subject.md)).
A small registry file lists the subjects and the active path.
The database has numbered migrations. New tables and columns have English names ([decision 0005](../decisions/0005-english-for-code-and-docs.md)).

Satisfies: `SYS_STUDY_LocalData`, `SYS_STUDY_OriginRecord`, `SYS_STUDY_UnitSplit`, `SYS_STUDY_StructureEdit`, `SYS_STUDY_ItemSourceLink`, `SYS_STUDY_PathUpdate`, `SYS_STUDY_PathChoice`, `SYS_STUDY_InputRecord`, `SYS_STUDY_TimeTarget`.
Component: `CMP_Store`.

## 1. Entities

```mermaid
flowchart TB
    subject[Subject] --> source[Source: one raw file and its origin]
    source --> unit[Unit: tree node with a parent and a locator span]
    unit --> passage[Passage: text and locator]
    unit --> figure[Figure: image, page, region, caption]
    unit --> card[Unit card: summary, key terms, prerequisites, idea units]
    card --> cite[Citation: passage and quote]
    subject --> path[Learning path: goal, deadline, time target, settings]
    path --> pversion[Path version: ordered units and groups]
    path --> enabled[Enabled plugins]
    pversion --> item[Learning item: type, body, answer, rubric]
    item --> cite
    item --> sched[Item schedule: FSRS state]
    unit --> usched[Unit schedule: FSRS state of the recall]
    item --> input[Input: content, context, time, duration]
    input --> grade[Grade: self, rule or agent; score, levels, comment]
    input --> file[Input file]
    item --> flag[Flag]
    path --> session[Prepared session: items, order, media]
    path --> activity[Activity: heartbeats]
    item --> narration[Narration text]
    narration --> speech[Speech file]
```

## 2. Tables

### 2.1 Corpus

| Table | Main columns | Notes |
|---|---|---|
| `source` | `id`, `title`, `type`, `language`, `origin_url`, `origin_path`, `entered_at`, `sha256`, `raw_path`, `parent_id`, `license_note` | `SYS_STUDY_OriginRecord`. `parent_id` groups the sources of a course |
| `ingest_run` | `id`, `source_id`, `ingestor`, `ingestor_version`, `started_at`, `ended_at`, `report_json` | One row per ingest; the latest is current |
| `unit` | `id`, `source_id`, `parent_id`, `ordinal`, `title`, `structure_origin`, `locator_start_json`, `locator_end_json`, `words`, `seconds`, `is_leaf`, `retired_at` | `SYS_STUDY_UnitSplit`. `structure_origin` is `toc`, `heading`, `media_chapter`, `topic_cut`, `page_range` or `manual` |
| `unit_edit` | `id`, `op`, `args_json`, `reason`, `author`, `at` | `SYS_STUDY_StructureEdit`. Applied again after each detection |
| `unit_id_map` | `old_id`, `new_id`, `edit_id` | Old unit to new units |
| `passage` | `id`, `unit_id`, `ordinal`, `text`, `locator_json`, `ocr` | `id` is a hash of the source id, the normalized text, the locator and the occurrence of that text and locator in the source |
| `passage_fts` | FTS5 over `prefix` and `text` | BM25 |
| `passage_vector` | `passage_id`, `model`, `vector` | Model name and version per row |
| `figure` | `id`, `unit_id`, `file_path`, `page`, `region_json`, `caption` | `SYS_STUDY_UnitFigures` |
| `unit_card` | `id`, `unit_id`, `summary`, `key_terms_json`, `prerequisites_json`, `idea_units_json`, `author`, `written_at` | `SYS_STUDY_UnitCard` |
| `citation` | `id`, `owner_kind`, `owner_id`, `passage_id`, `quote`, `match_position` | Owner is a card statement, an idea unit or an item |

### 2.2 Paths and items

| Table | Main columns | Notes |
|---|---|---|
| `path` | `id`, `title`, `goal`, `deadline`, `desired_retention`, `voice`, `voice_language`, `current_version` | `SYS_STUDY_PathGoal` |
| `path_version` | `path_id`, `version`, `document_json`, `submitted_at` | Each submitted document, kept |
| `path_unit` | `path_id`, `version`, `ordinal`, `unit_id` | `SYS_STUDY_PathUnits` |
| `path_group` | `path_id`, `version`, `group_id`, `kind`, `member_kind`, `member_id` | `confusable` or `skill` |
| `time_target` | `path_id`, `weekday`, `minutes`, `valid_from` | `SYS_STUDY_TimeTarget` |
| `item` | `id`, `path_id`, `unit_id`, `type_id`, `type_major`, `body_json`, `answer_json`, `rubric_json`, `media_json`, `template_json`, `origin`, `version`, `status`, `created_at` | `SYS_STUDY_ItemSourceLink`, `SYS_STUDY_ItemVariants`. `origin` is `agent`, `learner` or `imported`. `template_json` is null unless the item is a template |
| `item_flag` | `id`, `item_id`, `reason`, `flagged_at`, `handled_at`, `action`, `note` | `SYS_STUDY_ItemFlag` |
| `narration` | `id`, `item_id`, `unit_id`, `text`, `speech_key` | `SYS_STUDY_NarrationText` |
| `speech_file` | `key`, `path`, `voice`, `language`, `model`, `seconds` | `SYS_STUDY_LocalSpeech` |

A new path version keeps each item whose unit stays in the path, with its inputs and its schedule (`SYS_STUDY_PathUpdate`).
An item of a unit that leaves the path gets `status = retired`. Its records stay.

### 2.3 Schedules, sessions and inputs

| Table | Main columns | Notes |
|---|---|---|
| `item_schedule` | `item_id`, `fsrs_json`, `due`, `stability`, `difficulty`, `reps`, `lapses`, `last_review` | One row per item; a template has one row |
| `unit_schedule` | `path_id`, `unit_id`, `fsrs_json`, `due`, `last_recall` | `SYS_STUDY_UnitMemoryModel` |
| `fsrs_params` | `id`, `params_json`, `fitted_at`, `review_count` | `SYS_STUDY_SubjectParameters` |
| `prepared_session` | `id`, `path_id`, `day`, `device`, `built_at`, `items_json`, `state` | `SYS_STUDY_SessionPrebuild` |
| `session` | `id`, `path_id`, `prepared_id`, `device`, `started_at`, `ended_at`, `active_seconds` | |
| `activity` | `session_id`, `at`, `kind` | Heartbeats for `SYS_STUDY_ActiveTime` |
| `input` | `id`, `session_id`, `item_id`, `unit_id`, `kind`, `context`, `content_json`, `variant_json`, `plugin_version`, `confidence`, `started_at`, `seconds` | `SYS_STUDY_InputRecord`. `context` is `review`, `test`, `pretest` or `practice` |
| `input_file` | `id`, `input_id`, `path`, `media_type`, `bytes` | `SYS_STUDY_FileInput` |
| `grade` | `id`, `input_id`, `grader`, `score`, `rating`, `steps_json`, `criteria_json`, `feedback`, `comment`, `graded_at` | `grader` is `rule`, `plugin`, `self` or `agent`. One self or rule grade and at most one agent grade per input |
| `metric_value` | `input_id`, `metric`, `value`, `unit` | `SYS_STUDY_PracticeTask` |
| `plan_day` | `path_id`, `computed_at`, `day`, `ordinal`, `task_kind`, `ref_id`, `minutes`, `reason_json` | Roadmap rows; `reason_json` holds the numbers that made each task |

### 2.4 Plugins, jobs and settings

| Table or file | Content |
|---|---|
| `registry.json` | Subjects, their folders and the active path |
| `plugins/<id>/<version>/plugin.json` | Installed plugin and its files |
| `plugins/index.json` | Installed plugin versions, install dates and check reports |
| `path_plugin` | `path_id`, `plugin_id`, `major`, `enabled_at`, `disabled_at` |
| `job` | `id`, `kind`, `args_json`, `state`, `progress`, `result_json`, `error_json`, `created_at`, `ended_at` |
| `param` | `key`, `value_json`, `changed_at` |
| `organon_migration` | Applied migrations of the new track |
| `migration_audit` | Row counts before and after each migration |

## 3. Rules

1. **Enumerations** (`structure_origin`, `context`, `grader`, `origin`, `kind`) are `StrEnum` types in code and `CHECK` constraints in SQL.
2. **JSON columns** are validated at the boundary by the schema of their owner: the item type for `body_json`, `answer_json` and `content_json`, the path schema for `document_json`.
3. **No update of history.** Inputs and grades are never changed. A correction adds a row.
4. **Every value traces to rows.** Progress values are queries over `input`, `grade` and the schedules (`SYS_STUDY_ProgressFromRecords`).
5. **Files by reference.** The database stores file paths under the subject folder. It never stores raw corpus files.
6. **Backup before migration.** Each migration first copies the database with the SQLite online backup API and runs `PRAGMA integrity_check` on the copy.

The mapping of the existing database to these tables is in [migration.md](migration.md).
