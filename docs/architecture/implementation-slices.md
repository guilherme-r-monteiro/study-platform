# Implementation slices and open questions

Each slice is independently shippable and testable. Each slice keeps the PSCPP installation working. Each slice delivers the system requirements in its "Delivers" column ([../requirements/system-requirements.md](../requirements/system-requirements.md)). A slice is done when the verification of each delivered requirement passes.

## Slices

| # | Slice | Content | Test that proves it | Delivers | Depends on |
|---|---|---|---|---|---|
| 1 | Store foundation | `study/store`: connection, `study_migration` track, online backup with integrity check, `migration_audit`; offline test setup | Backup exists and passes the check; legacy `migracao` unchanged; tests run with no server | `SYS_STUDY_BackupBeforeMigration`, `SYS_STUDY_DatabasePerPath`, `SYS_STUDY_OfflineTests` | none |
| 2 | Workspace registry | `workspace.toml`, PSCPP `path.toml` that points to the current paths | Invalid manifest gives a typed error; PSCPP manifest loads in a fixture | `SYS_STUDY_WorkspaceRegistry` | 1 |
| 3 | Operation registry and CLI | Registry with groups, `study` CLI with JSON output | Each CLI output matches its output schema | `SYS_STUDY_OperationRegistry`, `SYS_STUDY_CommandLine` | 2 |
| 4 | Generic views over PSCPP | Phase A views with namespaced text ids | View row counts equal legacy counts; ids unique in `item`, `attempt`, `item_schedule` | `SYS_STUDY_LegacyCompatibility`, `SYS_STUDY_StableIds` | 1 |
| 5 | Progress on PSCPP | Unit state, performance tree and series, origin filters, dispute exclusion, over the views | Contract tests: same numbers as `pscpp/desempenho.py` | `SYS_STUDY_PerformanceTree`, `SYS_STUDY_PerformanceSeries`, `SYS_STUDY_UnitState`, `SYS_STUDY_OriginSeparation`, `SYS_STUDY_ItemDispute`, `SYS_STUDY_TraceableValues` | 3, 4 |
| 6 | Session timing | `session_activity` heartbeats, idle timeout, manual session, reading-speed guard | Unit tests on active-second rules; existing session routes pass | `SYS_STUDY_SessionTiming`, `SYS_STUDY_ManualSession`, `SYS_STUDY_ReadingTime` | 1 |
| 7 | Time budget planner | `time_budget`, estimates, adherence and correction ratios, day fill, legacy fallback | Pure-function tests per rule; with no budget the plan equals `pscpp/agenda.py` | `SYS_STUDY_TimeBudget`, `SYS_STUDY_TaskEstimates`, `SYS_STUDY_PlanAdaptation`, `SYS_STUDY_DayPlan`, `SYS_STUDY_LegacyPlanFallback` | 5, 6 |
| 8 | Planner on screen | Budget editor, minutes per task, projection on the Planning screen | API test; manual check on the test server (port 8766, copy of the database) | `SYS_STUDY_TimeBudget`, `SYS_STUDY_DayPlan` | 7 |
| 9 | Blueprint contract | JSON Schemas of all blueprint files, catalog listing, validator with the report format, part protocols | Each rule of blueprint §4 has a failing fixture and a passing fixture | `SYS_STUDY_BlueprintFormat`, `SYS_STUDY_BlueprintCatalog`, `SYS_STUDY_BlueprintValidation`, `SYS_STUDY_PluginProtocols` | 3 |
| 10 | Ingestion and jobs | Built-in ingestors (`markdown`, `plain_text`, `pdf_text`, `html`, `word_list`, `pptx`), dry run, background jobs | Fixture folders give the expected units and passages; job status moves to done | `SYS_STUDY_CorpusIngestion`, `SYS_STUDY_BackgroundJobs` | 9 |
| 11 | Blueprint apply | `path.init`, `path.apply`, `path.activate`; retire on removal | Apply twice gives the same database; a removed item keeps its attempts | `SYS_STUDY_BlueprintApply`, `SYS_STUDY_HistoryPreservedOnUpdate`, `SYS_STUDY_PathIsData`, `SYS_STUDY_DatabasePerPath` | 10 |
| 12 | Item kinds and FSRS review | Ten item kinds with deterministic grading and self-rating; FSRS; review sessions | Grading table per kind; FSRS state after a fixed rating sequence; session order | `SYS_STUDY_DeterministicGrading`, `SYS_STUDY_ItemFSRS`, `SYS_STUDY_ReviewSession` | 11 |
| 13 | Review cycles with recall | Generic cycles, recall and rating, interval rule, implicit cycles | Pure-function tests equal to the current `pscpp/agenda.py` and `pscpp/atividade.py` rules | `SYS_STUDY_CycleRecall`, `SYS_STUDY_CycleInterval`, `SYS_STUDY_ImplicitCycle` | 11 |
| 14 | Practice tests | Tests from blueprint definitions; context `test` | Test answers count in progress; review answers do not | `SYS_STUDY_PracticeTestRun` | 12 |
| 15 | Web UI for any learning path | Path selector; reader, reviews, tests and progress read the active learning path; local-only bind; one start command | PSCPP screens unchanged with PSCPP active (existing API tests); bind address test | `SYS_STUDY_PathSelector`, `SYS_STUDY_Reader`, `SYS_STUDY_LocalOnlyServer`, `SYS_STUDY_SingleCommandRun` | 5, 13, 14 |
| 16 | Search, linkers and derivers | BM25 and embedding search for any learning path; linkers; `cloze_from_passages`, `flashcards_from_word_list`; glossary lookup | A known query returns the expected passage in the top 3; derived items pass validation | `SYS_STUDY_SearchAndLinks` | 10, 12 |
| 17 | Audio for any learning path | Recording on a unit, clips, local transcription in the language of `path.toml`; read-only sources | Fixture transcript windows follow the R1 rules; no write to source folders | `SYS_STUDY_LocalRecording`, `SYS_STUDY_LocalTranscription`, `SYS_STUDY_ReadOnlySources` | 10 |
| 18 | MCP setup server | MCP server from the setup group (stdio) | Tool list equals the setup group; no other tool is listed | `SYS_STUDY_SetupTools`, `SYS_STUDY_SetupOnlyMcp` | 3, 11 |
| 19 | Setup skill | `new-learning-path` skill that follows blueprint §5 | Dry run on a fixture corpus ends with a valid, applied blueprint | `SYS_STUDY_SetupSkill` | 18 |
| 20 | PSCPP as a learning path | PSCPP blueprint that adopts the existing data; PSCPP catalog parts | `path.validate` passes; PSCPP screens unchanged | `SYS_STUDY_PathIsData`, `SYS_STUDY_LegacyCompatibility` | 11, 15 |
| 21 | Test learning path: Spanish | Claude sets up Spanish only through the setup tools and the blueprint | `VAL_STUDY_TestPathWithoutCode`: no platform code change; the learner studies it in the web UI | `SYS_STUDY_PathIsData`, `SYS_STUDY_SetupTools`, `SYS_STUDY_SetupSkill` | 15 to 19 |
| 22 to 29 | Phase C storage flip, one slice per group | Disputes, reading, sessions, cycles, schedule and attempts, items, units and passages, recordings | Per group: counts and checksums equal; ids unique; legacy routes pass through compatibility views; a row written through a compatibility view is read back through the dependent legacy views (`atividade`, `gravacao_unica`) | `SYS_STUDY_LegacyCompatibility`, `SYS_STUDY_StableIds`, `SYS_STUDY_BackupBeforeMigration` | 5 and the slice that ports the group |
| 30 | PSCPP code into catalog parts | Remaining `pscpp/` code moves to `CMP_PscppParts` | Full existing test suite passes from the new location | `SYS_STUDY_PluginProtocols`, `SYS_STUDY_LegacyCompatibility` | 22 to 29 |
| 31 | Repository checks | English docs check, tracked-file check, dependency check for LLM clients | CI check fails on a tracked database file or on an LLM client dependency | `SYS_STUDY_EnglishDocs`, `SYS_STUDY_NoPrivateDataInRepo`, `SYS_STUDY_NoLLMClient` | none |

Slices 1 to 8 give value to the current PSCPP learner without a new learning path. Slices 9 to 19 give the blueprint and the setup. Slice 20 makes PSCPP a learning path. Slice 21 proves the blueprint end to end; Spanish is a test of the platform, not part of its scope. Slices 22 to 30 can wait without blocking new learning paths. Slice 31 can run at any time.

Every system requirement is delivered by at least one slice. A requirement added later (for example from the research report on the state of the art in learning) gets a new slice or joins an existing one.

## Open questions for the user

1. **Time budget.** Is a budget per weekday enough, or is a weekly total with free days better?
2. **Plan versus PSCPP cycles.** Must the PSCPP learner keep the current plan in cycles per day until the exam, or try the minutes plan now? The design keeps the current plan until a budget is set.
3. **Public name and license.** What name for the public project and package (the design uses `study` as a working name)? Which license (MIT, Apache-2.0, AGPL-3.0)?
4. **Screen language.** Must the web UI support more than one language (Portuguese and English), or stay in Portuguese for now?
5. **Storage flip.** Is the Phase C flip of the PSCPP database wanted before the exam (November 2027), or only after it? The design works with the PSCPP data behind views for as long as needed.
6. **Setup client.** Will Claude set up learning paths only from Claude Code on the same computer, or also from Claude Desktop? This decides if the MCP setup server needs an HTTP transport in addition to stdio.

Resolved: the platform has no LLM call, and Claude only sets up learning paths ([ADR 0006](../decisions/0006-no-llm-in-the-study-loop.md)).
