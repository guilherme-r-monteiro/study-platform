# Decision records

Each record states one significant choice and the system requirements it satisfies ([../requirements/system-requirements.md](../requirements/system-requirements.md)). Status values: `proposed`, `accepted`, `superseded`.
The architecture that uses these decisions is in [../architecture/](../architecture/README.md).

## Current decisions

| # | Decision | Satisfies | Status |
|---|---|---|---|
| [0004](0004-evolve-in-place-with-views.md) | Evolve the current code in place; read the existing data through views, then copy per group | The migration constraint (no system requirement) | proposed |
| [0005](0005-english-for-code-and-docs.md) | English for new code, schema and docs; the existing interface text stays | Repository convention | proposed |
| [0010](0010-optional-later-agent-grade.md) | No LLM call in a study session; an optional agent grade comes later through the API | `SYS_STUDY_StudyOffline`, `SYS_STUDY_Rubric`, `SYS_STUDY_SelfGradeAtOnce`, `SYS_STUDY_AgentGrade`, `SYS_STUDY_ReviewQueue` | proposed |
| [0011](0011-path-as-json-document-through-the-api.md) | A learning path is a versioned JSON document that the agent writes through the API | `SYS_STUDY_PathSchema`, `SYS_STUDY_PathAccept`, `SYS_STUDY_PathErrors`, `SYS_STUDY_PathUpdate`, `SYS_STUDY_PathGoal`, `SYS_STUDY_PathUnits`, `SYS_STUDY_PathChoice` | proposed |
| [0012](0012-http-api-from-one-operation-registry.md) | One operation registry gives the HTTP API, the OpenAPI description and the command line | `SYS_STUDY_ApiOperations`, `SYS_STUDY_ApiDescription`, `SYS_STUDY_ApiValidation`, `SYS_STUDY_AgentGuide` | proposed |
| [0013](0013-one-database-per-subject.md) | One SQLite database and one file folder per subject | `SYS_STUDY_LocalData`, `SYS_STUDY_RawCorpus`, `SYS_STUDY_PathChoice`, `SYS_STUDY_InputRecord` | proposed |
| [0014](0014-structure-first-hybrid-retrieval.md) | Structure-first units and passages, hybrid search, agent-written unit cards | Corpus requirements: `SYS_STUDY_TextExtraction` to `SYS_STUDY_StructureEdit` | proposed |
| [0015](0015-plugin-contracts-and-kit.md) | Six plugin kinds on versioned contracts, with a plugin kit for agents | `SYS_STUDY_PluginKit`, `SYS_STUDY_PluginInstall`, `SYS_STUDY_ItemTypePlugin`, `SYS_STUDY_ItemTypeCatalog` and the plugin contracts | proposed |
| [0016](0016-plugin-isolation.md) | Browser plugin parts in sandboxed frames; server parts in worker processes | `SYS_STUDY_ToolEmbed`, `SYS_STUDY_ItemTypePlugin`, `SYS_STUDY_CodeSandbox`, `SYS_STUDY_RichText` | proposed |
| [0017](0017-code-runs-in-the-browser.md) | Learner code runs in the browser with WebAssembly, never on the server | `SYS_STUDY_CodeItem`, `SYS_STUDY_CodeSandbox`, `SYS_STUDY_TestFeedback` | proposed |
| [0018](0018-local-text-to-speech.md) | Kokoro-82M on the CPU for local text-to-speech | `SYS_STUDY_LocalSpeech`, `SYS_STUDY_SpeechAhead`, `SYS_STUDY_NarrationPlayback`, `SYS_STUDY_VoiceSettings` | proposed |
| [0019](0019-web-stack.md) | Keep FastAPI and plain JavaScript modules without a build step | `SYS_STUDY_PhoneLayout`, `SYS_STUDY_RichText`, `SYS_STUDY_WideBlocks`, `SYS_STUDY_SessionStart`, `SYS_STUDY_SingleCommandStart` | proposed |
| [0020](0020-fsrs-for-items-and-units.md) | FSRS for items and for leaf units, with idea-unit recall | `SYS_STUDY_ItemFsrs`, `SYS_STUDY_UnitMemoryModel`, `SYS_STUDY_IdeaUnitRecall` and the scheduling requirements | proposed |
| [0021](0021-plan-from-measured-time-and-simulation.md) | Plan from the measured time, with retention and new work from a workload simulation | The time and roadmap requirements | proposed |
| [0022](0022-phone-access-over-tailscale.md) | Phone access through Tailscale; agent writes only from the computer | `SYS_STUDY_LoopbackServer`, `SYS_STUDY_PrivateNetworkAccess` | proposed |
| [0023](0023-name-organon-and-apache-license.md) | The project is named Organon and is licensed under Apache-2.0 | Repository convention; `SYS_STUDY_InstallFromRepo` | accepted |
| [0024](0024-large-packages-on-demand.md) | Docling, the FSRS optimizer and PyTorch install only when a subject needs them | `SYS_STUDY_InstallFromRepo`, `SYS_STUDY_FormulaExtraction`, `SYS_STUDY_UnitFigures`, `SYS_STUDY_SubjectParameters` | accepted |

## Superseded decisions

They stay as the record of the earlier design. Their requirement ids are from the earlier draft.

| # | Decision | Superseded by |
|---|---|---|
| [0001](0001-learning-path-blueprint.md) | A learning path is a blueprint package of text files | [0011](0011-path-as-json-document-through-the-api.md) |
| [0002](0002-tool-interface-for-claude.md) | One operation registry; MCP for setup operations only | [0012](0012-http-api-from-one-operation-registry.md) |
| [0003](0003-one-database-per-learning-path.md) | One SQLite database per learning path | [0013](0013-one-database-per-subject.md) |
| [0006](0006-no-llm-in-the-study-loop.md) | No LLM in the study loop; Claude sets up learning paths only | [0010](0010-optional-later-agent-grade.md) |
| [0007](0007-plan-in-minutes-with-adaptive-ratios.md) | Plan in minutes, adapted by ratios | [0021](0021-plan-from-measured-time-and-simulation.md) |
| [0008](0008-fsrs-for-items-and-cycles-for-topics.md) | FSRS for items; review cycles for topics | [0020](0020-fsrs-for-items-and-units.md) |
| [0009](0009-deterministic-grading-and-self-rating.md) | Deterministic grading and self-rating with a fixed list of kinds | [0015](0015-plugin-contracts-and-kit.md) |
