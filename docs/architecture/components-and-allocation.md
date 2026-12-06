# Components and allocation

Every system requirement of [../requirements/system-requirements.md](../requirements/system-requirements.md) is allocated to at least one component. Every component satisfies at least one system requirement. A proposed component without a requirement is removed from the design.

## 1. Component view

```mermaid
flowchart TB
    subgraph surfaces[Surfaces]
        web[CMP_WebUi]
        cli[CMP_Cli]
        mcp[CMP_McpServer]
        skill[CMP_SetupSkill]
    end
    subgraph core[Core]
        services[CMP_Services]
        workspace[CMP_Workspace]
        blueprint[CMP_Blueprint]
        scheduler[CMP_Scheduler]
        activity[CMP_Activity]
        progress[CMP_Progress]
        planner[CMP_Planner]
        jobs[CMP_Jobs]
        media[CMP_Media]
    end
    subgraph parts[Catalog]
        catalog[CMP_Catalog]
        pscpp[CMP_PscppParts]
    end
    subgraph data[Data]
        store[CMP_Store]
        bridge[CMP_LegacyBridge]
    end
    skill --> mcp
    web --> services
    cli --> services
    mcp --> services
    services --> workspace
    services --> blueprint
    services --> scheduler
    services --> activity
    services --> progress
    services --> planner
    services --> jobs
    services --> media
    blueprint --> catalog
    scheduler --> catalog
    planner --> catalog
    catalog --> pscpp
    workspace --> store
    blueprint --> store
    scheduler --> store
    activity --> store
    progress --> store
    planner --> store
    media --> store
    store --> bridge
```

`CMP_RepositoryPolicy` is not a runtime component. It holds the repository rules and their automatic checks.

## 2. Components

| Component | Location | Responsibility | Satisfies |
|---|---|---|---|
| `CMP_Store` | `study/store/` | Connection, migration track, backup, audit, repositories | `SYS_STUDY_DatabasePerPath`, `SYS_STUDY_BackupBeforeMigration`, `SYS_STUDY_StableIds` |
| `CMP_LegacyBridge` | `study/store/migrations/` (views) | Generic views over PSCPP tables, later compatibility views and triggers | `SYS_STUDY_LegacyCompatibility`, `SYS_STUDY_StableIds` |
| `CMP_PscppParts` | `study/plugins/pscpp/` | Catalog parts from PSCPP: PowerPoint ingestor, class difficulty, spreadsheet import | `SYS_STUDY_LegacyCompatibility`, `SYS_STUDY_LegacyPlanFallback` |
| `CMP_Workspace` | `study/services/workspace` | Registry of learning paths and the active one | `SYS_STUDY_WorkspaceRegistry` |
| `CMP_Blueprint` | `study/blueprint/` | Schemas, loader, validator, apply | `SYS_STUDY_BlueprintFormat`, `SYS_STUDY_BlueprintValidation`, `SYS_STUDY_BlueprintApply`, `SYS_STUDY_HistoryPreservedOnUpdate`, `SYS_STUDY_PathIsData` |
| `CMP_Catalog` | `study/plugins/` | Protocols and built-in parts: ingestors, item kinds, builders, derivers, linkers, modifiers | `SYS_STUDY_BlueprintCatalog`, `SYS_STUDY_CorpusIngestion`, `SYS_STUDY_SearchAndLinks`, `SYS_STUDY_DeterministicGrading`, `SYS_STUDY_PluginProtocols` |
| `CMP_Scheduler` | `study/engine/` (fsrs, cycles) | FSRS per item, review cycles, review sessions | `SYS_STUDY_ItemFSRS`, `SYS_STUDY_CycleRecall`, `SYS_STUDY_CycleInterval`, `SYS_STUDY_ImplicitCycle`, `SYS_STUDY_ReviewSession`, `SYS_STUDY_ItemDispute` |
| `CMP_Activity` | `study/engine/` (activity) | Sessions, reading, attempts, tests | `SYS_STUDY_ReadingTime`, `SYS_STUDY_SessionTiming`, `SYS_STUDY_ManualSession`, `SYS_STUDY_PracticeTestRun` |
| `CMP_Progress` | `study/engine/` (performance) | Unit state, performance tree and series | `SYS_STUDY_PerformanceTree`, `SYS_STUDY_PerformanceSeries`, `SYS_STUDY_UnitState`, `SYS_STUDY_OriginSeparation`, `SYS_STUDY_TraceableValues`, `SYS_STUDY_ItemDispute` |
| `CMP_Planner` | `study/planner/` | Budget, estimates, adaptation, day fill, legacy fallback | `SYS_STUDY_TimeBudget`, `SYS_STUDY_TaskEstimates`, `SYS_STUDY_PlanAdaptation`, `SYS_STUDY_DayPlan`, `SYS_STUDY_LegacyPlanFallback`, `SYS_STUDY_TraceableValues` |
| `CMP_Media` | `study/media/` | Recordings, local transcription, windows, clips | `SYS_STUDY_LocalRecording`, `SYS_STUDY_LocalTranscription`, `SYS_STUDY_ReadOnlySources` |
| `CMP_Jobs` | `study/jobs/` | Background jobs with status and low priority | `SYS_STUDY_BackgroundJobs` |
| `CMP_Services` | `study/services/` | Operations and the operation registry | `SYS_STUDY_OperationRegistry` |
| `CMP_Cli` | `study/cli/` | CLI generated from the registry | `SYS_STUDY_CommandLine` |
| `CMP_McpServer` | `study/mcp/` | MCP server generated from the setup group | `SYS_STUDY_SetupTools`, `SYS_STUDY_SetupOnlyMcp` |
| `CMP_WebUi` | `study/web/` | FastAPI app and screens for study, review, tests, plan and progress | `SYS_STUDY_PathSelector`, `SYS_STUDY_Reader`, `SYS_STUDY_ReadingTime`, `SYS_STUDY_SessionTiming`, `SYS_STUDY_PracticeTestRun`, `SYS_STUDY_LocalOnlyServer`, `SYS_STUDY_SingleCommandRun` |
| `CMP_SetupSkill` | `skills/new-learning-path/` | Claude Code skill for the setup steps | `SYS_STUDY_SetupSkill` |
| `CMP_RepositoryPolicy` | `.gitignore`, `pyproject.toml`, CI checks | Rules on tracked files, dependencies, language and tests | `SYS_STUDY_EnglishDocs`, `SYS_STUDY_NoPrivateDataInRepo`, `SYS_STUDY_OfflineTests`, `SYS_STUDY_NoLLMClient` |

## 3. Allocation of each system requirement

| System requirement | Components |
|---|---|
| `SYS_STUDY_BackgroundJobs` | `CMP_Jobs` |
| `SYS_STUDY_BackupBeforeMigration` | `CMP_Store` |
| `SYS_STUDY_BlueprintApply` | `CMP_Blueprint` |
| `SYS_STUDY_BlueprintCatalog` | `CMP_Catalog` |
| `SYS_STUDY_BlueprintFormat` | `CMP_Blueprint` |
| `SYS_STUDY_BlueprintValidation` | `CMP_Blueprint` |
| `SYS_STUDY_CommandLine` | `CMP_Cli` |
| `SYS_STUDY_CorpusIngestion` | `CMP_Catalog` |
| `SYS_STUDY_CycleInterval` | `CMP_Scheduler` |
| `SYS_STUDY_CycleRecall` | `CMP_Scheduler` |
| `SYS_STUDY_DatabasePerPath` | `CMP_Store` |
| `SYS_STUDY_DayPlan` | `CMP_Planner` |
| `SYS_STUDY_DeterministicGrading` | `CMP_Catalog` |
| `SYS_STUDY_EnglishDocs` | `CMP_RepositoryPolicy` |
| `SYS_STUDY_HistoryPreservedOnUpdate` | `CMP_Blueprint` |
| `SYS_STUDY_ImplicitCycle` | `CMP_Scheduler` |
| `SYS_STUDY_ItemDispute` | `CMP_Scheduler`, `CMP_Progress` |
| `SYS_STUDY_ItemFSRS` | `CMP_Scheduler` |
| `SYS_STUDY_LegacyCompatibility` | `CMP_LegacyBridge`, `CMP_PscppParts` |
| `SYS_STUDY_LegacyPlanFallback` | `CMP_PscppParts`, `CMP_Planner` |
| `SYS_STUDY_LocalOnlyServer` | `CMP_WebUi` |
| `SYS_STUDY_LocalRecording` | `CMP_Media` |
| `SYS_STUDY_LocalTranscription` | `CMP_Media` |
| `SYS_STUDY_ManualSession` | `CMP_Activity` |
| `SYS_STUDY_NoLLMClient` | `CMP_RepositoryPolicy` |
| `SYS_STUDY_NoPrivateDataInRepo` | `CMP_RepositoryPolicy` |
| `SYS_STUDY_OfflineTests` | `CMP_RepositoryPolicy` |
| `SYS_STUDY_OperationRegistry` | `CMP_Services` |
| `SYS_STUDY_OriginSeparation` | `CMP_Progress` |
| `SYS_STUDY_PathIsData` | `CMP_Blueprint` |
| `SYS_STUDY_PathSelector` | `CMP_WebUi` |
| `SYS_STUDY_PerformanceSeries` | `CMP_Progress` |
| `SYS_STUDY_PerformanceTree` | `CMP_Progress` |
| `SYS_STUDY_PlanAdaptation` | `CMP_Planner` |
| `SYS_STUDY_PluginProtocols` | `CMP_Catalog` |
| `SYS_STUDY_PracticeTestRun` | `CMP_Activity`, `CMP_WebUi` |
| `SYS_STUDY_ReadOnlySources` | `CMP_Media` |
| `SYS_STUDY_Reader` | `CMP_WebUi` |
| `SYS_STUDY_ReadingTime` | `CMP_Activity`, `CMP_WebUi` |
| `SYS_STUDY_ReviewSession` | `CMP_Scheduler` |
| `SYS_STUDY_SearchAndLinks` | `CMP_Catalog` |
| `SYS_STUDY_SessionTiming` | `CMP_Activity`, `CMP_WebUi` |
| `SYS_STUDY_SetupOnlyMcp` | `CMP_McpServer` |
| `SYS_STUDY_SetupSkill` | `CMP_SetupSkill` |
| `SYS_STUDY_SetupTools` | `CMP_McpServer` |
| `SYS_STUDY_SingleCommandRun` | `CMP_WebUi` |
| `SYS_STUDY_StableIds` | `CMP_Store`, `CMP_LegacyBridge` |
| `SYS_STUDY_TaskEstimates` | `CMP_Planner` |
| `SYS_STUDY_TimeBudget` | `CMP_Planner` |
| `SYS_STUDY_TraceableValues` | `CMP_Progress`, `CMP_Planner` |
| `SYS_STUDY_UnitState` | `CMP_Progress` |
| `SYS_STUDY_WorkspaceRegistry` | `CMP_Workspace` |
