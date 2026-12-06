# Agent API

The agent of the learner, from any vendor, uses one HTTP API with JSON.
The web interface uses the same API. Each operation is one function in one operation registry.
The registry generates the HTTP routes, the OpenAPI description and the command line.

Satisfies: `SYS_STUDY_ApiOperations`, `SYS_STUDY_ApiDescription`, `SYS_STUDY_ApiValidation`, `SYS_STUDY_AgentGuide`, `SYS_STUDY_SubjectRecordApi`, `SYS_STUDY_LearnerRecordApi`, `SYS_STUDY_AgentItems`, `SYS_STUDY_RecordsSince`, `SYS_STUDY_ReviewQueue`, `SYS_STUDY_AgentGrade`, `SYS_STUDY_ItemTypeCatalog`, `SYS_STUDY_PluginInstall`, `SYS_STUDY_NarrationText`.
Components: `CMP_Api`, `CMP_AgentGuide`, `CMP_Records`, and the services that each operation calls.
Decision: [0012](../decisions/0012-http-api-from-one-operation-registry.md).

## 1. Style

| Topic | Rule |
|---|---|
| Base path | `/api/v1` |
| Description | OpenAPI 3.1 at `/api/v1/openapi.json`, generated from the Pydantic models of each operation (`SYS_STUDY_ApiDescription`). The `operationId` is the operation name, for example `get_outline` |
| Input validation | Each request body and parameter has a schema. A request that breaks it gets status 422 and `{"errors": [{"field": "items[3].citations[0].quote", "code": "too_short", "message": "..."}]}` (`SYS_STUDY_ApiValidation`) |
| Domain errors | Typed: `citation_mismatch`, `unknown_unit`, `item_type_not_enabled`, `schema_violation`, `plugin_check_failed`, `version_conflict`. Status 409 or 422, same `errors` shape |
| Long work | Ingest, index, speech, plugin checks and prebuild are jobs. The call returns `job_id`; `get_job` returns the state and the result |
| Paging | Lists take `limit` and return `next_cursor` |
| Time | ISO 8601 with time zone |
| Ids | Text ids. Each subject has its own id space |
| Access | The server listens on 127.0.0.1. Write operations of the agent group refuse requests that come through the private network ([decision 0022](../decisions/0022-phone-access-over-tailscale.md)) |
| Language model | None. The API never calls a model |

## 2. Operations

The "Who" column says which client uses the operation: **A** agent, **W** web interface.

### 2.1 Subjects and jobs

| Operation | Who | Input | Output |
|---|---|---|---|
| `list_subjects` | A, W | none | Subjects with id, title, language, paths |
| `create_subject` | A | Title, language | Subject id |
| `get_job` | A, W | Job id | State, progress, result or typed error |

### 2.2 Corpus

| Operation | Who | Input | Output | Requirement |
|---|---|---|---|---|
| `add_source` | A | URL or local file path, type, language, title, optional ingestor | Source id, job id | `SYS_STUDY_SourceDownload`, `SYS_STUDY_OriginRecord` |
| `list_sources` | A, W | Subject | Sources with origin, language, size, ingest state | `SYS_STUDY_CorpusView` |
| `get_ingest_report` | A | Source | Report of [corpus-pipeline.md §4.3](corpus-pipeline.md#43-ingestion-report) | `SYS_STUDY_IngestReport` |
| `get_outline` | A, W | Subject or source, depth, `with_cards` | Unit tree | `SYS_STUDY_CorpusOutline` |
| `get_unit` | A, W | Unit, `format` (text or passages) | Full text in reading order, passages with ids and locators, figures | `SYS_STUDY_UnitRead` |
| `get_passage`, `get_context` | A, W | Passage, neighbors before and after | Text, locator, unit path, source origin | `SYS_STUDY_UnitRead` |
| `search` | A | Query, scope, mode (`lexical`, `semantic`, `hybrid`), k, `rerank` | Ranked units with passages, locators, scores | `SYS_STUDY_CorpusSearch`, `SYS_STUDY_SearchResultSize` |
| `related_units` | A | Unit, k | Units of other sources with scores | `SYS_STUDY_RelatedUnits` |
| `edit_structure` | A | `split`, `merge`, `rename` or `move`, reason | New unit ids, old-to-new map | `SYS_STUDY_StructureEdit` |
| `put_unit_card` | A | Unit, summary, key terms, prerequisites, citations | Card id or a typed error per citation | `SYS_STUDY_UnitCard` |
| `verify_citation` | A | Passage, quote | Match, best position, similarity | `SYS_STUDY_VerifyCitation` |

### 2.3 Learning paths

| Operation | Who | Input | Output | Requirement |
|---|---|---|---|---|
| `get_path_schema` | A | Version | JSON Schema of the learning-path document | `SYS_STUDY_PathSchema` |
| `put_path` | A | Path document | Path id and version, or each error with its JSON pointer and a message | `SYS_STUDY_PathAccept`, `SYS_STUDY_PathErrors`, `SYS_STUDY_PathUpdate` |
| `get_path`, `list_paths` | A, W | Path or subject | Path with goal, deadline, time target, units, groups, settings | `SYS_STUDY_PathGoal`, `SYS_STUDY_PathUnits` |
| `set_active_path` | W | Path | Active path | `SYS_STUDY_PathChoice` |
| `update_path_settings` | W | Deadline, time target per weekday, voice and language | New settings | `SYS_STUDY_PathSettingsView`, `SYS_STUDY_TimeTarget`, `SYS_STUDY_VoiceSettings` |

The learning-path document ([decision 0011](../decisions/0011-path-as-json-document-through-the-api.md)):

| Field | Content |
|---|---|
| `schema_version` | Version of the path schema |
| `id`, `title`, `goal` | Identity and the goal of the learner |
| `deadline` | Optional date |
| `time_target` | Minutes per weekday, with the date from which they are valid |
| `desired_retention` | Optional, 0.80 to 0.95, default 0.90 |
| `units` | Ordered list of leaf unit ids |
| `groups` | Optional groups: `confusable` or `skill`, each with its unit ids or item ids |
| `voice` | Optional voice and language of the narration |

### 2.4 Items, narration and flags

| Operation | Who | Input | Output | Requirement |
|---|---|---|---|---|
| `get_item_types` | A | Path | Enabled item types with their schemas, needs and grade recipes | `SYS_STUDY_ItemTypeCatalog` |
| `add_items` | A | Path, items (type, unit, body, answer, rubric, media, citations) | Item ids, or a typed error per item and per citation | `SYS_STUDY_AgentItems`, `SYS_STUDY_ItemSourceLink`, `SYS_STUDY_ItemCitationCheck` |
| `update_item`, `retire_item` | A | Item, new body or answer, reason | New item version; records stay | `SYS_STUDY_PathUpdate` |
| `put_narration` | A | Item or unit, narration text | Narration id; a speech job starts | `SYS_STUDY_NarrationText` |
| `list_flags` | A | Path, state | Open flags with item, reason, date | `SYS_STUDY_ItemFlag` |
| `handle_flag` | A | Flag, action (`fixed`, `retired`, `kept`), note | Flag closed | `SYS_STUDY_ItemFlag` |

### 2.5 Plugins

| Operation | Who | Input | Output | Requirement |
|---|---|---|---|---|
| `list_plugins` | A, W | none | Installed plugins, versions, kinds, server parts, paths that enable them | `SYS_STUDY_PluginInstall` |
| `install_plugin` | A | Folder path or archive | Plugin version, or each failed check of the contract | `SYS_STUDY_PluginInstall` |
| `enable_plugin`, `disable_plugin` | A | Path, plugin, major version | Enabled plugins of the path | `SYS_STUDY_PluginInstall` |
| `migrate_items` | A | Path, plugin, from major version | Migrated item count, or errors | `SYS_STUDY_PluginInstall` |

### 2.6 Records

| Operation | Who | Input | Output | Requirement |
|---|---|---|---|---|
| `get_subject_record` | A | Subject | Sources with origins, unit tree summary, paths | `SYS_STUDY_SubjectRecordApi` |
| `get_learner_record` | A | Path | Goal, inputs with grades, progress values, review states, study time | `SYS_STUDY_LearnerRecordApi` |
| `get_records_since` | A | Path, date and time, cursor | Inputs, flags and path changes after that time | `SYS_STUDY_RecordsSince` |
| `get_weak_points` | A, W | Unit or path | Items ranked by wrong answers | `SYS_STUDY_WeakPoints` |
| `get_input_history` | A, W | Item or unit | Inputs in time order with grades and source links | `SYS_STUDY_InputHistory` |
| `get_review_queue` | A | Path | Inputs with a rubric, a self-grade and no agent grade | `SYS_STUDY_ReviewQueue` |
| `put_agent_grade` | A | Input, level per criterion, comment | Agent grade id | `SYS_STUDY_AgentGrade` |

### 2.7 Study (web interface)

| Operation | Who | Output | Requirement |
|---|---|---|---|
| `get_today` | W | The next prepared session and the tasks of the day | `SYS_STUDY_SessionStart` |
| `get_session` | W | Items in order, with media links and view assets | `SYS_STUDY_SessionPrebuild` |
| `submit_input` | W | Grade, feedback, correct answer, source link, next item | `SYS_STUDY_InputRecord`, `SYS_STUDY_SelfGradeAtOnce` |
| `upload_input_file` | W | File id for a photo, drawing, recording, video or MIDI file | `SYS_STUDY_FileInput` |
| `flag_item` | W | Flag id | `SYS_STUDY_ItemFlag` |
| `post_activity` | W | Accepted heartbeat | `SYS_STUDY_ActiveTime` |
| `get_progress`, `get_roadmap`, `get_time_details` | W | Values of the tracking sections | [plan-and-time.md](plan-and-time.md) |

## 3. Command line

The `organon` command exposes each operation of the registry with the same names and JSON input and output, for scripts and for agents that prefer a shell:

```text
organon serve
organon api add_source --json '{"subject": "s1", "url": "https://example.org/book.pdf"}'
organon plugin check ./circuit-board
```

## 4. Agent guide

`AGENT_GUIDE.md` at the repository root is a plain-text guide for any agent (`SYS_STUDY_AgentGuide`). It has:

1. How to find the server and read the OpenAPI description.
2. The workflow to collect a corpus: `create_subject`, `add_source`, `get_job`, `get_ingest_report`, `edit_structure`.
3. The workflow to design a path: `get_outline`, `get_unit`, `put_unit_card`, `related_units`, `get_path_schema`, `put_path`.
4. The workflow to write material: `get_item_types`, `get_unit`, `add_items` with citations, `put_narration`.
5. The workflow to continue later: `get_records_since`, `list_flags`, `get_weak_points`, `get_review_queue`, `put_agent_grade`.
6. The workflow to add a tool: the [plugin kit](plugin-architecture.md#7-the-plugin-kit).
7. The rules: cite passages with exact quotes; read a full unit before writing its items; never write outside the API.

A contract test checks that each operation that the guide names exists in the OpenAPI description.
