# Decision records

Each record states one significant choice for the subject-agnostic platform and the system requirements it satisfies ([../requirements/system-requirements.md](../requirements/system-requirements.md)). Status values: `proposed`, `accepted`, `superseded`.

| # | Decision | Satisfies | Status |
|---|---|---|---|
| [0001](0001-learning-path-blueprint.md) | A learning path is a blueprint package of text files, validated and applied by the platform | `SYS_STUDY_BlueprintFormat`, `SYS_STUDY_BlueprintApply`, `SYS_STUDY_PathIsData`, `SYS_STUDY_HistoryPreservedOnUpdate` | proposed |
| [0002](0002-tool-interface-for-claude.md) | One operation registry; CLI and HTTP for all operations; MCP for setup operations only | `SYS_STUDY_OperationRegistry`, `SYS_STUDY_CommandLine`, `SYS_STUDY_SetupTools`, `SYS_STUDY_SetupOnlyMcp` | proposed |
| [0003](0003-one-database-per-learning-path.md) | One SQLite database per learning path | `SYS_STUDY_DatabasePerPath`, `SYS_STUDY_WorkspaceRegistry` | proposed |
| [0004](0004-evolve-in-place-with-views.md) | Evolve the current code in place; migrate PSCPP through views, then flip storage per group | `SYS_STUDY_LegacyCompatibility`, `SYS_STUDY_StableIds`, `SYS_STUDY_BackupBeforeMigration` | proposed |
| [0005](0005-english-for-code-and-docs.md) | English for new code, schema and docs; Portuguese UI text stays | `SYS_STUDY_EnglishDocs` | proposed |
| [0006](0006-no-llm-in-the-study-loop.md) | No LLM in the study loop; Claude sets up learning paths only | `SYS_STUDY_NoLLMClient`, `SYS_STUDY_SetupOnlyMcp`, `SYS_STUDY_DeterministicGrading` | superseded by 0010 |
| [0007](0007-plan-in-minutes-with-adaptive-ratios.md) | Plan in minutes, adapted by adherence and estimate-correction ratios | `SYS_STUDY_TimeBudget`, `SYS_STUDY_TaskEstimates`, `SYS_STUDY_PlanAdaptation`, `SYS_STUDY_DayPlan`, `SYS_STUDY_LegacyPlanFallback` | proposed |
| [0008](0008-fsrs-for-items-and-cycles-for-topics.md) | FSRS schedules items; review cycles with active recall schedule topics | `SYS_STUDY_ItemFSRS`, `SYS_STUDY_CycleRecall`, `SYS_STUDY_CycleInterval`, `SYS_STUDY_ImplicitCycle`, `SYS_STUDY_ReviewSession` | proposed |
| [0009](0009-deterministic-grading-and-self-rating.md) | Deterministic grading; open answers self-rated against a reference | `SYS_STUDY_DeterministicGrading`, `SYS_STUDY_PracticeTestRun` | proposed |
| [0010](0010-optional-later-agent-grade.md) | No LLM call in a study session; an optional agent grade comes later through the API | `SYS_STUDY_StudyOffline`, `SYS_STUDY_Rubric`, `SYS_STUDY_SelfGradeAtOnce`, `SYS_STUDY_AgentGrade`, `SYS_STUDY_ReviewQueue` | proposed |
