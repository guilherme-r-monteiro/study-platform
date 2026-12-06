# System requirements

Status: proposal for review. Date: 2026-12-06.

Each system requirement traces to its parent stakeholder requirements in [stakeholder-requirements.md](stakeholder-requirements.md). The allocation to components is in [../architecture/components-and-allocation.md](../architecture/components-and-allocation.md).

Verification methods: **T** test (automatic, no running service), **I** inspection, **D** demonstration, **A** analysis.

## Learning paths and blueprint

| Id | Requirement | Parents | Verification |
|---|---|---|---|
| `SYS_STUDY_WorkspaceRegistry` | The platform shall keep a registry of the installed learning paths and of the active one. | `REQ_STUDY_ChooseLearningPath` | T |
| `SYS_STUDY_PathSelector` | The web UI shall let the learner change the active learning path. | `REQ_STUDY_ChooseLearningPath` | T |
| `SYS_STUDY_BlueprintFormat` | The platform shall define each blueprint file with a versioned JSON Schema. | `REQ_STUDY_BlueprintContract` | I, T |
| `SYS_STUDY_BlueprintCatalog` | The platform shall list its built-in ingestors, item kinds, topic builders, derivers, linkers and modifiers, with the option schema of each. | `REQ_STUDY_BlueprintContract`, `REQ_STUDY_NoPlatformChangeForPath` | T |
| `SYS_STUDY_BlueprintValidation` | If a blueprint breaks a validation rule, then the platform shall refuse it and report the file, the key or line, the rule and a message for each error. | `REQ_STUDY_ValidateBeforeUse` | T |
| `SYS_STUDY_BlueprintApply` | When a valid blueprint is applied, the platform shall create or update the learning-path database, and the same blueprint applied twice shall give the same database. | `REQ_STUDY_BlueprintContract`, `REQ_STUDY_NoPlatformChangeForPath` | T |
| `SYS_STUDY_HistoryPreservedOnUpdate` | When a blueprint is applied again, the platform shall retire removed entries and shall not change attempts, sessions, cycles, reading, recordings or budgets. | `REQ_STUDY_ExtendPath` | T |
| `SYS_STUDY_PathIsData` | A learning path shall consist only of blueprint files and corpus files, with no code. | `REQ_STUDY_NoPlatformChangeForPath` | I, D |
| `SYS_STUDY_CorpusIngestion` | The platform shall convert each source into units and passages with the ingestor that the blueprint names. | `REQ_STUDY_ActiveReading`, `REQ_STUDY_BlueprintContract` | T |
| `SYS_STUDY_SearchAndLinks` | The platform shall search the corpus by exact word and by meaning, and shall link items and recordings to units with the link origin and score. | `REQ_STUDY_SetupWithClaude`, `REQ_STUDY_ActiveReading` | T |

## Setup by Claude

| Id | Requirement | Parents | Verification |
|---|---|---|---|
| `SYS_STUDY_SetupTools` | The platform shall expose the setup operations (catalog, schema, init, ingest, unit read, search, validate, apply, activate, job status) as MCP tools. | `REQ_STUDY_SetupWithClaude` | T |
| `SYS_STUDY_SetupOnlyMcp` | The MCP server shall expose no operation outside the setup group. | `REQ_STUDY_ClaudeSetupOnly` | T |
| `SYS_STUDY_SetupSkill` | The repository shall contain a Claude Code skill that follows the blueprint setup steps. | `REQ_STUDY_SetupWithClaude` | D |
| `SYS_STUDY_NoLLMClient` | The platform shall contain no LLM client and no LLM credential handling. | `REQ_STUDY_StudyWithoutLLM`, `REQ_STUDY_ClaudeSetupOnly` | I |

## Reading, recall and review

| Id | Requirement | Parents | Verification |
|---|---|---|---|
| `SYS_STUDY_Reader` | The web UI shall show each unit as text that fits a phone screen. | `REQ_STUDY_ActiveReading` | D |
| `SYS_STUDY_ReadingTime` | The platform shall record the visible seconds of each unit, and shall not count reading faster than a configured characters-per-second limit. | `REQ_STUDY_ActiveReading`, `REQ_STUDY_AdaptPlanToTime` | T |
| `SYS_STUDY_CycleRecall` | When the learner finishes a topic review, the platform shall record a recall value from 0.2 to 1.0 and a rating (hard, good, easy). | `REQ_STUDY_ActiveRecall` | T |
| `SYS_STUDY_CycleInterval` | The platform shall compute the next topic review date from the review scale, the last recall, the last rating and the topic score. | `REQ_STUDY_SpacedRepetition`, `REQ_STUDY_ActiveRecall` | T |
| `SYS_STUDY_ImplicitCycle` | When study outside the plan covers at least the configured share of a topic's characters, the platform shall record an implicit review cycle. | `REQ_STUDY_SpacedRepetition` | T |
| `SYS_STUDY_ItemFSRS` | The platform shall schedule each reviewed item with FSRS. | `REQ_STUDY_SpacedRepetition` | T |
| `SYS_STUDY_ReviewSession` | The platform shall build review sessions that mix item kinds and origins, in the order: due, wrong last time, new. | `REQ_STUDY_SpacedRepetition`, `REQ_STUDY_ActiveRecall` | T |

## Tests and grading

| Id | Requirement | Parents | Verification |
|---|---|---|---|
| `SYS_STUDY_DeterministicGrading` | The platform shall grade each item kind with a deterministic rule or with a learner self-rating against a reference answer. | `REQ_STUDY_PracticeTests`, `REQ_STUDY_StudyWithoutLLM` | T |
| `SYS_STUDY_PracticeTestRun` | The platform shall run a practice test and record each answer with the context `test`. | `REQ_STUDY_PracticeTests` | T |
| `SYS_STUDY_ItemDispute` | When the learner disputes an item, the platform shall exclude it from every score and schedule until the learner restores it. | `REQ_STUDY_PracticeTests`, `REQ_STUDY_TraceableNumbers` | T |
| `SYS_STUDY_OriginSeparation` | The platform shall keep item origins (course, setup, learner, derived) separate in the data and in every filter. | `REQ_STUDY_TrackProgress`, `REQ_STUDY_TraceableNumbers` | T |

## Progress

| Id | Requirement | Parents | Verification |
|---|---|---|---|
| `SYS_STUDY_PerformanceTree` | The platform shall show the score, the count and the weight for each node of the source tree and of the outline tree, from test answers only. | `REQ_STUDY_TrackProgress` | T |
| `SYS_STUDY_PerformanceSeries` | The platform shall show the score of each node as a series by test or by week. | `REQ_STUDY_TrackProgress` | T |
| `SYS_STUDY_UnitState` | The platform shall derive the level of each unit from recorded activity only. | `REQ_STUDY_TrackProgress`, `REQ_STUDY_ActiveReading` | T |
| `SYS_STUDY_TraceableValues` | The platform shall compute each displayed value from database rows, and each planned task shall store the numbers that produced it. | `REQ_STUDY_TraceableNumbers` | I, T |

## Plan and time

| Id | Requirement | Parents | Verification |
|---|---|---|---|
| `SYS_STUDY_TimeBudget` | The platform shall store a time budget in minutes per weekday, with the date from which it is valid. | `REQ_STUDY_SetTimeBudget` | T |
| `SYS_STUDY_SessionTiming` | The platform shall measure active session seconds from heartbeats sent while the page is visible, and shall stop counting after the idle timeout. | `REQ_STUDY_AdaptPlanToTime` | T |
| `SYS_STUDY_ManualSession` | The platform shall let the learner add a manual session for study done outside the platform. | `REQ_STUDY_AdaptPlanToTime` | T |
| `SYS_STUDY_TaskEstimates` | The platform shall estimate the minutes of each plan task from the measured times of the learner, with defaults before there is data. | `REQ_STUDY_AdaptPlanToTime` | T |
| `SYS_STUDY_PlanAdaptation` | The platform shall adapt the projection with an adherence ratio and the estimates with a correction ratio per task kind, both with a 7-day half-life and clipped to a range. | `REQ_STUDY_AdaptPlanToTime` | T |
| `SYS_STUDY_DayPlan` | The platform shall fill each day with due reviews, due topics and new content by priority, within the budget of the day. | `REQ_STUDY_SetTimeBudget`, `REQ_STUDY_SpacedRepetition` | T |
| `SYS_STUDY_LegacyPlanFallback` | While no time budget is set, the platform shall give the current PSCPP plan in review cycles per day. | `REQ_STUDY_KeepExistingData` | T |

## Audio

| Id | Requirement | Parents | Verification |
|---|---|---|---|
| `SYS_STUDY_LocalRecording` | Where audio is enabled, the platform shall record audio on a unit and play recordings and clips by start and end time. | `REQ_STUDY_OwnRecordings` | T, D |
| `SYS_STUDY_LocalTranscription` | The platform shall transcribe recordings on the local computer in the language of the learning path. | `REQ_STUDY_OwnRecordings`, `REQ_STUDY_PrivateLocalData` | T |
| `SYS_STUDY_ReadOnlySources` | The platform shall not move, delete or rewrite a source file or a recording. | `REQ_STUDY_PrivateLocalData`, `REQ_STUDY_KeepExistingData` | T, I |
| `SYS_STUDY_BackgroundJobs` | The platform shall run ingestion, transcription and linking as background jobs with a status and a low priority. | `REQ_STUDY_SetupWithClaude`, `REQ_STUDY_OwnRecordings` | T |

## Data and compatibility

| Id | Requirement | Parents | Verification |
|---|---|---|---|
| `SYS_STUDY_DatabasePerPath` | The platform shall keep the data of each learning path in its own SQLite file. | `REQ_STUDY_PrivateLocalData`, `REQ_STUDY_KeepExistingData` | T |
| `SYS_STUDY_LocalOnlyServer` | The server shall listen on 127.0.0.1 only. | `REQ_STUDY_PrivateLocalData` | T |
| `SYS_STUDY_BackupBeforeMigration` | Before a migration runs, the platform shall make an online backup of the database and shall stop if the backup fails the integrity check. | `REQ_STUDY_KeepExistingData` | T |
| `SYS_STUDY_LegacyCompatibility` | The platform shall give the current PSCPP code and screens the same data, through generic views first and compatibility views after a storage change. | `REQ_STUDY_KeepExistingData` | T |
| `SYS_STUDY_StableIds` | The platform shall give unique, stable text ids to items and attempts that come from more than one legacy table. | `REQ_STUDY_KeepExistingData` | T |

## Contributors and public use

| Id | Requirement | Parents | Verification |
|---|---|---|---|
| `SYS_STUDY_OperationRegistry` | The platform shall declare each operation once, with typed input and output models, in one registry. | `REQ_STUDY_EasyFeatureAddition`, `REQ_STUDY_SetupWithClaude` | T |
| `SYS_STUDY_CommandLine` | The platform shall expose every registered operation on a CLI with JSON output. | `REQ_STUDY_EasyFeatureAddition`, `REQ_STUDY_SetupWithClaude` | T |
| `SYS_STUDY_PluginProtocols` | The platform shall define each catalog part type as a typed protocol, and external parts shall register through a Python entry point group. | `REQ_STUDY_EasyFeatureAddition`, `REQ_STUDY_NoPlatformChangeForPath` | T |
| `SYS_STUDY_OfflineTests` | All automatic tests shall run with no running server or external service. | `REQ_STUDY_EasyFeatureAddition`, `REQ_STUDY_SimpleInstall` | T |
| `SYS_STUDY_SingleCommandRun` | The platform shall start with one command after the requirements are installed. | `REQ_STUDY_SimpleInstall` | D |
| `SYS_STUDY_EnglishDocs` | New code, schema names and documentation shall be in English. | `REQ_STUDY_PublicRepository` | I |
| `SYS_STUDY_NoPrivateDataInRepo` | The repository shall not track databases, corpus files, recordings or course material. | `REQ_STUDY_PublicRepository`, `REQ_STUDY_PrivateLocalData` | I, T |

## Coverage of stakeholder requirements

| Stakeholder requirement | System requirements |
|---|---|
| `REQ_STUDY_ChooseLearningPath` | `SYS_STUDY_WorkspaceRegistry`, `SYS_STUDY_PathSelector` |
| `REQ_STUDY_SetTimeBudget` | `SYS_STUDY_TimeBudget`, `SYS_STUDY_DayPlan` |
| `REQ_STUDY_AdaptPlanToTime` | `SYS_STUDY_ReadingTime`, `SYS_STUDY_SessionTiming`, `SYS_STUDY_ManualSession`, `SYS_STUDY_TaskEstimates`, `SYS_STUDY_PlanAdaptation` |
| `REQ_STUDY_ActiveReading` | `SYS_STUDY_CorpusIngestion`, `SYS_STUDY_SearchAndLinks`, `SYS_STUDY_Reader`, `SYS_STUDY_ReadingTime`, `SYS_STUDY_UnitState` |
| `REQ_STUDY_ActiveRecall` | `SYS_STUDY_CycleRecall`, `SYS_STUDY_CycleInterval`, `SYS_STUDY_ReviewSession` |
| `REQ_STUDY_SpacedRepetition` | `SYS_STUDY_CycleInterval`, `SYS_STUDY_ImplicitCycle`, `SYS_STUDY_ItemFSRS`, `SYS_STUDY_ReviewSession`, `SYS_STUDY_DayPlan` |
| `REQ_STUDY_PracticeTests` | `SYS_STUDY_DeterministicGrading`, `SYS_STUDY_PracticeTestRun`, `SYS_STUDY_ItemDispute` |
| `REQ_STUDY_TrackProgress` | `SYS_STUDY_OriginSeparation`, `SYS_STUDY_PerformanceTree`, `SYS_STUDY_PerformanceSeries`, `SYS_STUDY_UnitState` |
| `REQ_STUDY_TraceableNumbers` | `SYS_STUDY_ItemDispute`, `SYS_STUDY_OriginSeparation`, `SYS_STUDY_TraceableValues` |
| `REQ_STUDY_StudyWithoutLLM` | `SYS_STUDY_NoLLMClient`, `SYS_STUDY_DeterministicGrading` |
| `REQ_STUDY_KeepExistingData` | `SYS_STUDY_LegacyPlanFallback`, `SYS_STUDY_ReadOnlySources`, `SYS_STUDY_DatabasePerPath`, `SYS_STUDY_BackupBeforeMigration`, `SYS_STUDY_LegacyCompatibility`, `SYS_STUDY_StableIds` |
| `REQ_STUDY_PrivateLocalData` | `SYS_STUDY_LocalTranscription`, `SYS_STUDY_ReadOnlySources`, `SYS_STUDY_DatabasePerPath`, `SYS_STUDY_LocalOnlyServer`, `SYS_STUDY_NoPrivateDataInRepo` |
| `REQ_STUDY_OwnRecordings` | `SYS_STUDY_LocalRecording`, `SYS_STUDY_LocalTranscription`, `SYS_STUDY_BackgroundJobs` |
| `REQ_STUDY_BlueprintContract` | `SYS_STUDY_BlueprintFormat`, `SYS_STUDY_BlueprintCatalog`, `SYS_STUDY_BlueprintApply`, `SYS_STUDY_CorpusIngestion` |
| `REQ_STUDY_NoPlatformChangeForPath` | `SYS_STUDY_BlueprintCatalog`, `SYS_STUDY_BlueprintApply`, `SYS_STUDY_PathIsData`, `SYS_STUDY_PluginProtocols` |
| `REQ_STUDY_SetupWithClaude` | `SYS_STUDY_SearchAndLinks`, `SYS_STUDY_SetupTools`, `SYS_STUDY_SetupSkill`, `SYS_STUDY_BackgroundJobs`, `SYS_STUDY_OperationRegistry`, `SYS_STUDY_CommandLine` |
| `REQ_STUDY_ClaudeSetupOnly` | `SYS_STUDY_SetupOnlyMcp`, `SYS_STUDY_NoLLMClient` |
| `REQ_STUDY_ValidateBeforeUse` | `SYS_STUDY_BlueprintValidation` |
| `REQ_STUDY_ExtendPath` | `SYS_STUDY_HistoryPreservedOnUpdate` |
| `REQ_STUDY_SimpleInstall` | `SYS_STUDY_OfflineTests`, `SYS_STUDY_SingleCommandRun` |
| `REQ_STUDY_PublicRepository` | `SYS_STUDY_EnglishDocs`, `SYS_STUDY_NoPrivateDataInRepo` |
| `REQ_STUDY_EasyFeatureAddition` | `SYS_STUDY_OperationRegistry`, `SYS_STUDY_CommandLine`, `SYS_STUDY_PluginProtocols`, `SYS_STUDY_OfflineTests` |
