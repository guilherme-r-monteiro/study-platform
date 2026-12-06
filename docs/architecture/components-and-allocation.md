# Components and allocation

This document gives the components (C4 level 3) and the allocation of each system requirement to the components that satisfy it.
The rules of the [requirements README](../requirements/README.md) apply: each system requirement has at least one component, and each component has at least one system requirement.

The existing installation is not a component. Its parts move into the components below, as [migration.md](migration.md) says.

## 1. Component view

```mermaid
flowchart TB
    subgraph browser[Browser]
        shell[CMP_WebShell] --> study[CMP_StudyViews]
        shell --> inputv[CMP_InputViews]
        shell --> track[CMP_TrackingViews]
        shell --> setup[CMP_SetupViews]
        study --> render[CMP_RenderPipeline]
        inputv --> render
        inputv --> frames[CMP_FrameHost]
        render --> frames
    end
    subgraph server[Platform server]
        api[CMP_Api] --> corpus[CMP_CorpusService]
        api --> intake[CMP_SourceIntake]
        api --> paths[CMP_PathService]
        api --> items[CMP_ItemBank]
        api --> plugins[CMP_PluginHost]
        api --> records[CMP_Records]
        api --> sessions[CMP_SessionBuilder]
        api --> recorder[CMP_InputRecorder]
        api --> progress[CMP_Progress]
        api --> planner[CMP_Planner]
        api --> time[CMP_TimeTracker]
        intake --> ingest[CMP_IngestPipeline]
        ingest --> index[CMP_CorpusIndex]
        corpus --> index
        recorder --> grade[CMP_GradeService]
        grade --> sched[CMP_Scheduler]
        sessions --> sched
        planner --> sched
        sessions --> speech[CMP_Speech]
        ingest --> trans[CMP_Transcriber]
        recorder --> trans
        grade --> plugins
        ingest --> plugins
        jobs[CMP_JobRunner] --> ingest
        jobs --> speech
        jobs --> sessions
        launcher[CMP_Launcher] --> api
        launcher --> jobs
        store[CMP_Store]
    end
    subgraph pluginset[Plugins]
        builtin[CMP_BuiltinItemTypes]
        ingestors[CMP_BuiltinIngestors]
        runner[CMP_PythonRunner]
    end
    subgraph repo[Repository]
        kit[CMP_PluginKit]
        guide[CMP_AgentGuide]
    end
    shell --> api
    frames --> builtin
    frames --> runner
    plugins --> builtin
    plugins --> ingestors
    kit --> plugins
## 2. Components

| Component | Container | Responsibility | Detail | System requirements |
|---|---|---|---|---|
| `CMP_Launcher` | Server | Install and start commands, settings, bind to the loopback address, private-network instructions | [deployment-and-access.md](deployment-and-access.md) | `SYS_STUDY_InstallFromRepo`, `SYS_STUDY_SingleCommandStart`, `SYS_STUDY_LoopbackServer`, `SYS_STUDY_PrivateNetworkAccess` |
| `CMP_Store` | Server | Subject database, migrations, backup, file folders of a subject | [data-model.md](data-model.md) | `SYS_STUDY_LocalData`, `SYS_STUDY_RawCorpus` |
| `CMP_Api` | Server | Operation registry, HTTP routes, OpenAPI description, input validation, command line | [agent-api.md](agent-api.md) | `SYS_STUDY_ApiOperations`, `SYS_STUDY_ApiDescription`, `SYS_STUDY_ApiValidation` |
| `CMP_AgentGuide` | Repository | `AGENT_GUIDE.md`: API workflows for any agent | [agent-api.md](agent-api.md) | `SYS_STUDY_AgentGuide` |
| `CMP_JobRunner` | Server | Background jobs with a job table: ingest, index, speech, prebuild, parameter fit | [context-and-containers.md](context-and-containers.md) | `SYS_STUDY_SingleCommandStart`, `SYS_STUDY_SubjectParameters`, `SYS_STUDY_SpeechAhead`, `SYS_STUDY_SessionPrebuild` |
| `CMP_SourceIntake` | Server | Download and import of sources, raw corpus, origin record | [corpus-pipeline.md](corpus-pipeline.md) | `SYS_STUDY_SourceDownload`, `SYS_STUDY_RawCorpus`, `SYS_STUDY_OriginRecord` |
| `CMP_IngestPipeline` | Server | Runs the ingestor, structure detection, size rules, edits, passages, ingestion report | [corpus-pipeline.md](corpus-pipeline.md) | `SYS_STUDY_TextExtraction`, `SYS_STUDY_UnitSplit`, `SYS_STUDY_UnitFigures`, `SYS_STUDY_SourceFormats`, `SYS_STUDY_IngestReport`, `SYS_STUDY_StructureEdit` |
| `CMP_BuiltinIngestors` | Plugin | `pdf`, `pdf-docling`, `pptx`, `epub`, `html`, `text`, `media` ingestors | [corpus-pipeline.md](corpus-pipeline.md) | `SYS_STUDY_TextExtraction`, `SYS_STUDY_FormulaExtraction`, `SYS_STUDY_UnitFigures` |
| `CMP_CorpusIndex` | Server | FTS5 and vector index, hybrid search, related units | [corpus-pipeline.md](corpus-pipeline.md) | `SYS_STUDY_CorpusSearch`, `SYS_STUDY_RelatedUnits`, `SYS_STUDY_SearchResultSize` |
| `CMP_CorpusService` | Server | Outline, unit read, passages, unit cards, citation check | [corpus-pipeline.md](corpus-pipeline.md) | `SYS_STUDY_CorpusOutline`, `SYS_STUDY_UnitRead`, `SYS_STUDY_UnitCard`, `SYS_STUDY_VerifyCitation`, `SYS_STUDY_ItemCitationCheck` |
| `CMP_PathService` | Server | Path schema, path versions, goal, units, groups, settings, active path | [agent-api.md](agent-api.md) | `SYS_STUDY_PathSchema`, `SYS_STUDY_PathAccept`, `SYS_STUDY_PathErrors`, `SYS_STUDY_PathUpdate`, `SYS_STUDY_PathGoal`, `SYS_STUDY_PathUnits`, `SYS_STUDY_PathChoice`, `SYS_STUDY_VoiceSettings`, `SYS_STUDY_TimeTarget` |
| `CMP_ItemBank` | Server | Learning items, citations, media, narration texts, variants, flags | [data-model.md](data-model.md) | `SYS_STUDY_ItemSourceLink`, `SYS_STUDY_ItemCitationCheck`, `SYS_STUDY_PathUpdate`, `SYS_STUDY_ItemMedia`, `SYS_STUDY_NarrationText`, `SYS_STUDY_ItemFlag`, `SYS_STUDY_ItemVariants`, `SYS_STUDY_AgentItems` |
| `CMP_PluginHost` | Server | Plugin install and checks, registry, enable per path, catalog, plugin workers | [plugin-architecture.md](plugin-architecture.md) | `SYS_STUDY_SourceFormats`, `SYS_STUDY_ItemTypePlugin`, `SYS_STUDY_ItemTypeCatalog`, `SYS_STUDY_DeviceNeeds`, `SYS_STUDY_StateCheck`, `SYS_STUDY_AudioGraderPlugin`, `SYS_STUDY_PluginInstall` |
| `CMP_PluginKit` | Repository | `plugin-kit/`: templates, contract documents, offline test tool, `organon plugin` commands | [plugin-architecture.md](plugin-architecture.md) | `SYS_STUDY_PluginKit`, `SYS_STUDY_PluginInstall` |
| `CMP_GradeService` | Server | Grade recipes, worker grades, self-grades, rubrics, agent grades, score to rating | [learning-engine.md](learning-engine.md) | `SYS_STUDY_GradedRating`, `SYS_STUDY_StudyOffline`, `SYS_STUDY_ExercisesAndTests`, `SYS_STUDY_AnswerFeedback`, `SYS_STUDY_ItemTypePlugin`, `SYS_STUDY_PartialScore`, `SYS_STUDY_GraderFeedback`, `SYS_STUDY_NumericAnswer`, `SYS_STUDY_SymbolicAnswer`, `SYS_STUDY_StepItems`, `SYS_STUDY_FadedExamples`, `SYS_STUDY_StateCheck`, `SYS_STUDY_AudioGraderPlugin`, `SYS_STUDY_Rubric`, `SYS_STUDY_SelfGradeAtOnce`, `SYS_STUDY_AgentGrade` |
| `CMP_Scheduler` | Server | FSRS states of items and units, retention, parameters, deadline cap | [learning-engine.md](learning-engine.md) | `SYS_STUDY_ItemFsrs`, `SYS_STUDY_DesiredRetention`, `SYS_STUDY_SubjectParameters`, `SYS_STUDY_GradedRating`, `SYS_STUDY_UnitMemoryModel`, `SYS_STUDY_DeadlineCap`, `SYS_STUDY_IdeaUnitRecall`, `SYS_STUDY_PartialScore`, `SYS_STUDY_ItemVariants`, `SYS_STUDY_SelfGradeAtOnce`, `SYS_STUDY_PredictedRetention` |
| `CMP_SessionBuilder` | Server | Prepared sessions per device: order, relearning, pretests, groups, speech | [learning-engine.md](learning-engine.md) | `SYS_STUDY_RelearningCriterion`, `SYS_STUDY_ConfusableInterleave`, `SYS_STUDY_SpeechAhead`, `SYS_STUDY_SessionPrebuild`, `SYS_STUDY_StudyOffline`, `SYS_STUDY_ExercisesAndTests`, `SYS_STUDY_Pretest`, `SYS_STUDY_DeviceNeeds`, `SYS_STUDY_SkillInterleave`, `SYS_STUDY_AgentItems` |
| `CMP_InputRecorder` | Server | Input records, files, confidence, contexts, history | [learning-engine.md](learning-engine.md) | `SYS_STUDY_WrittenInput`, `SYS_STUDY_ConfidenceRating`, `SYS_STUDY_Pretest`, `SYS_STUDY_InputRecord`, `SYS_STUDY_InputHistory`, `SYS_STUDY_TimedDrill`, `SYS_STUDY_FileInput`, `SYS_STUDY_PracticeTask` |
| `CMP_Progress` | Server | Scores per week, predicted retention, calibration, weak points, metric series | [plan-and-time.md](plan-and-time.md) | `SYS_STUDY_WeakPoints`, `SYS_STUDY_Calibration`, `SYS_STUDY_MetricSeries`, `SYS_STUDY_ProgressSeries`, `SYS_STUDY_ProgressFromRecords`, `SYS_STUDY_PredictedRetention` |
| `CMP_TimeTracker` | Server | Heartbeats, active time, time details | [plan-and-time.md](plan-and-time.md) | `SYS_STUDY_ActiveTime`, `SYS_STUDY_TimeDetails` |
| `CMP_Planner` | Server | Task estimates, workload simulation, roadmap, deadline need | [plan-and-time.md](plan-and-time.md) | `SYS_STUDY_TimeTarget`, `SYS_STUDY_TaskEstimates`, `SYS_STUDY_RoadmapFit`, `SYS_STUDY_RetentionFromBudget`, `SYS_STUDY_NewContentFromCapacity`, `SYS_STUDY_BacklogOrder`, `SYS_STUDY_LoadBalance`, `SYS_STUDY_DeadlineNeed`, `SYS_STUDY_DeadlineAlert`, `SYS_STUDY_RoadmapView` |
| `CMP_Speech` | Server | Text-to-speech engine, speech cache, voice settings | [speech-and-audio.md](speech-and-audio.md) | `SYS_STUDY_LocalSpeech`, `SYS_STUDY_SpeechAhead`, `SYS_STUDY_VoiceSettings` |
| `CMP_Transcriber` | Server | Local transcription of sources and spoken recalls | [speech-and-audio.md](speech-and-audio.md) | `SYS_STUDY_TextExtraction`, `SYS_STUDY_AudioRecall` |
| `CMP_Records` | Server | Subject record, learner record, records since a time, flags, review queue | [agent-api.md](agent-api.md) | `SYS_STUDY_ItemFlag`, `SYS_STUDY_AgentGrade`, `SYS_STUDY_ReviewQueue`, `SYS_STUDY_SubjectRecordApi`, `SYS_STUDY_LearnerRecordApi`, `SYS_STUDY_RecordsSince` |
| `CMP_WebShell` | Browser | Navigation, active path, device kind, heartbeat, phone layout | [web-interface.md](web-interface.md) | `SYS_STUDY_PhoneLayout`, `SYS_STUDY_WideBlocks`, `SYS_STUDY_SessionStart`, `SYS_STUDY_DeviceNeeds`, `SYS_STUDY_ActiveTime` |
| `CMP_RenderPipeline` | Browser | Markdown, math, code, tables, media, wide blocks | [web-interface.md](web-interface.md) | `SYS_STUDY_RichText`, `SYS_STUDY_WideBlocks`, `SYS_STUDY_ItemMedia` |
| `CMP_FrameHost` | Browser | Sandboxed frames and the message protocol for plugin parts | [plugin-architecture.md](plugin-architecture.md) | `SYS_STUDY_RichText`, `SYS_STUDY_ItemTypePlugin`, `SYS_STUDY_CodeItem`, `SYS_STUDY_CodeSandbox`, `SYS_STUDY_ToolEmbed` |
| `CMP_StudyViews` | Browser | Today, Read, Listen, Watch, Review cards, Source link | [web-interface.md](web-interface.md) | `SYS_STUDY_SourceLinkView`, `SYS_STUDY_RecallFirst`, `SYS_STUDY_RelearningCriterion`, `SYS_STUDY_ReadSection`, `SYS_STUDY_MediaSection`, `SYS_STUDY_NarrationPlayback`, `SYS_STUDY_CardSection`, `SYS_STUDY_SessionStart` |
| `CMP_InputViews` | Browser | Record recall, Write, Debate, Exercises, Tests, Practice, flags | [web-interface.md](web-interface.md) | `SYS_STUDY_AudioRecall`, `SYS_STUDY_IdeaUnitRecall`, `SYS_STUDY_WrittenInput`, `SYS_STUDY_ExercisesAndTests`, `SYS_STUDY_AnswerFeedback`, `SYS_STUDY_ConfidenceRating`, `SYS_STUDY_ItemFlag`, `SYS_STUDY_GraderFeedback`, `SYS_STUDY_TestFeedback`, `SYS_STUDY_AudioGraderPlugin`, `SYS_STUDY_FileInput`, `SYS_STUDY_Rubric` |
| `CMP_TrackingViews` | Browser | Progress, Plan, History | [web-interface.md](web-interface.md) | `SYS_STUDY_InputHistory`, `SYS_STUDY_WeakPoints`, `SYS_STUDY_Calibration`, `SYS_STUDY_MediaCompare`, `SYS_STUDY_AgentGrade`, `SYS_STUDY_MetricSeries`, `SYS_STUDY_ProgressSeries`, `SYS_STUDY_TimeDetails`, `SYS_STUDY_DeadlineAlert`, `SYS_STUDY_RoadmapView` |
| `CMP_SetupViews` | Browser | Corpus, Path setup | [web-interface.md](web-interface.md) | `SYS_STUDY_CorpusView`, `SYS_STUDY_PathAccept`, `SYS_STUDY_PathChoice`, `SYS_STUDY_PathSettingsView`, `SYS_STUDY_VoiceSettings` |
| `CMP_BuiltinItemTypes` | Plugin | Item types of the core, each a plugin on the item-type contract | [plugin-architecture.md](plugin-architecture.md) | `SYS_STUDY_NumericAnswer`, `SYS_STUDY_SymbolicAnswer`, `SYS_STUDY_ItemVariants`, `SYS_STUDY_StepItems`, `SYS_STUDY_FadedExamples`, `SYS_STUDY_ParsonsItem`, `SYS_STUDY_ImageRegionItem`, `SYS_STUDY_TimedDrill`, `SYS_STUDY_CodeItem`, `SYS_STUDY_TestFeedback`, `SYS_STUDY_ToolEmbed`, `SYS_STUDY_PracticeTask` |
| `CMP_PythonRunner` | Plugin | `python-wasm` code runner: the first runner on the code-runner contract | [plugin-architecture.md](plugin-architecture.md) | `SYS_STUDY_CodeItem`, `SYS_STUDY_CodeSandbox` |

## 3. Allocation of each system requirement

| System requirement | Components |
|---|---|
| `SYS_STUDY_InstallFromRepo` | `CMP_Launcher` |
| `SYS_STUDY_SingleCommandStart` | `CMP_Launcher`, `CMP_JobRunner` |
| `SYS_STUDY_LocalData` | `CMP_Store` |
| `SYS_STUDY_LoopbackServer` | `CMP_Launcher` |
| `SYS_STUDY_PrivateNetworkAccess` | `CMP_Launcher` |
| `SYS_STUDY_PhoneLayout` | `CMP_WebShell` |
| `SYS_STUDY_ApiOperations` | `CMP_Api` |
| `SYS_STUDY_ApiDescription` | `CMP_Api` |
| `SYS_STUDY_ApiValidation` | `CMP_Api` |
| `SYS_STUDY_AgentGuide` | `CMP_AgentGuide` |
| `SYS_STUDY_SourceDownload` | `CMP_SourceIntake` |
| `SYS_STUDY_RawCorpus` | `CMP_SourceIntake`, `CMP_Store` |
| `SYS_STUDY_OriginRecord` | `CMP_SourceIntake` |
| `SYS_STUDY_TextExtraction` | `CMP_IngestPipeline`, `CMP_BuiltinIngestors`, `CMP_Transcriber` |
| `SYS_STUDY_UnitSplit` | `CMP_IngestPipeline` |
| `SYS_STUDY_CorpusOutline` | `CMP_CorpusService` |
| `SYS_STUDY_UnitRead` | `CMP_CorpusService` |
| `SYS_STUDY_CorpusSearch` | `CMP_CorpusIndex` |
| `SYS_STUDY_UnitCard` | `CMP_CorpusService` |
| `SYS_STUDY_RelatedUnits` | `CMP_CorpusIndex` |
| `SYS_STUDY_VerifyCitation` | `CMP_CorpusService` |
| `SYS_STUDY_SearchResultSize` | `CMP_CorpusIndex` |
| `SYS_STUDY_FormulaExtraction` | `CMP_BuiltinIngestors` |
| `SYS_STUDY_UnitFigures` | `CMP_BuiltinIngestors`, `CMP_IngestPipeline` |
| `SYS_STUDY_SourceFormats` | `CMP_PluginHost`, `CMP_IngestPipeline` |
| `SYS_STUDY_IngestReport` | `CMP_IngestPipeline` |
| `SYS_STUDY_StructureEdit` | `CMP_IngestPipeline` |
| `SYS_STUDY_CorpusView` | `CMP_SetupViews` |
| `SYS_STUDY_ItemSourceLink` | `CMP_ItemBank` |
| `SYS_STUDY_SourceLinkView` | `CMP_StudyViews` |
| `SYS_STUDY_ItemCitationCheck` | `CMP_ItemBank`, `CMP_CorpusService` |
| `SYS_STUDY_PathSchema` | `CMP_PathService` |
| `SYS_STUDY_PathAccept` | `CMP_PathService`, `CMP_SetupViews` |
| `SYS_STUDY_PathErrors` | `CMP_PathService` |
| `SYS_STUDY_PathUpdate` | `CMP_PathService`, `CMP_ItemBank` |
| `SYS_STUDY_PathGoal` | `CMP_PathService` |
| `SYS_STUDY_PathUnits` | `CMP_PathService` |
| `SYS_STUDY_PathChoice` | `CMP_PathService`, `CMP_SetupViews` |
| `SYS_STUDY_PathSettingsView` | `CMP_SetupViews` |
| `SYS_STUDY_ItemFsrs` | `CMP_Scheduler` |
| `SYS_STUDY_RecallFirst` | `CMP_StudyViews` |
| `SYS_STUDY_DesiredRetention` | `CMP_Scheduler` |
| `SYS_STUDY_SubjectParameters` | `CMP_Scheduler`, `CMP_JobRunner` |
| `SYS_STUDY_GradedRating` | `CMP_Scheduler`, `CMP_GradeService` |
| `SYS_STUDY_RelearningCriterion` | `CMP_SessionBuilder`, `CMP_StudyViews` |
| `SYS_STUDY_UnitMemoryModel` | `CMP_Scheduler` |
| `SYS_STUDY_DeadlineCap` | `CMP_Scheduler` |
| `SYS_STUDY_ConfusableInterleave` | `CMP_SessionBuilder` |
| `SYS_STUDY_ReadSection` | `CMP_StudyViews` |
| `SYS_STUDY_RichText` | `CMP_RenderPipeline`, `CMP_FrameHost` |
| `SYS_STUDY_WideBlocks` | `CMP_RenderPipeline`, `CMP_WebShell` |
| `SYS_STUDY_ItemMedia` | `CMP_ItemBank`, `CMP_RenderPipeline` |
| `SYS_STUDY_MediaSection` | `CMP_StudyViews` |
| `SYS_STUDY_NarrationText` | `CMP_ItemBank` |
| `SYS_STUDY_LocalSpeech` | `CMP_Speech` |
| `SYS_STUDY_SpeechAhead` | `CMP_Speech`, `CMP_SessionBuilder`, `CMP_JobRunner` |
| `SYS_STUDY_NarrationPlayback` | `CMP_StudyViews` |
| `SYS_STUDY_VoiceSettings` | `CMP_PathService`, `CMP_Speech`, `CMP_SetupViews` |
| `SYS_STUDY_CardSection` | `CMP_StudyViews` |
| `SYS_STUDY_SessionPrebuild` | `CMP_SessionBuilder`, `CMP_JobRunner` |
| `SYS_STUDY_SessionStart` | `CMP_StudyViews`, `CMP_WebShell` |
| `SYS_STUDY_StudyOffline` | `CMP_SessionBuilder`, `CMP_GradeService` |
| `SYS_STUDY_AudioRecall` | `CMP_InputViews`, `CMP_Transcriber` |
| `SYS_STUDY_IdeaUnitRecall` | `CMP_InputViews`, `CMP_Scheduler` |
| `SYS_STUDY_WrittenInput` | `CMP_InputViews`, `CMP_InputRecorder` |
| `SYS_STUDY_ExercisesAndTests` | `CMP_GradeService`, `CMP_SessionBuilder`, `CMP_InputViews` |
| `SYS_STUDY_AnswerFeedback` | `CMP_GradeService`, `CMP_InputViews` |
| `SYS_STUDY_ConfidenceRating` | `CMP_InputViews`, `CMP_InputRecorder` |
| `SYS_STUDY_Pretest` | `CMP_SessionBuilder`, `CMP_InputRecorder` |
| `SYS_STUDY_InputRecord` | `CMP_InputRecorder` |
| `SYS_STUDY_InputHistory` | `CMP_InputRecorder`, `CMP_TrackingViews` |
| `SYS_STUDY_ItemFlag` | `CMP_ItemBank`, `CMP_InputViews`, `CMP_Records` |
| `SYS_STUDY_WeakPoints` | `CMP_Progress`, `CMP_TrackingViews` |
| `SYS_STUDY_Calibration` | `CMP_Progress`, `CMP_TrackingViews` |
| `SYS_STUDY_ItemTypePlugin` | `CMP_PluginHost`, `CMP_FrameHost`, `CMP_GradeService` |
| `SYS_STUDY_ItemTypeCatalog` | `CMP_PluginHost` |
| `SYS_STUDY_PartialScore` | `CMP_GradeService`, `CMP_Scheduler` |
| `SYS_STUDY_GraderFeedback` | `CMP_GradeService`, `CMP_InputViews` |
| `SYS_STUDY_DeviceNeeds` | `CMP_PluginHost`, `CMP_SessionBuilder`, `CMP_WebShell` |
| `SYS_STUDY_NumericAnswer` | `CMP_BuiltinItemTypes`, `CMP_GradeService` |
| `SYS_STUDY_SymbolicAnswer` | `CMP_BuiltinItemTypes`, `CMP_GradeService` |
| `SYS_STUDY_ItemVariants` | `CMP_BuiltinItemTypes`, `CMP_ItemBank`, `CMP_Scheduler` |
| `SYS_STUDY_StepItems` | `CMP_BuiltinItemTypes`, `CMP_GradeService` |
| `SYS_STUDY_FadedExamples` | `CMP_BuiltinItemTypes`, `CMP_GradeService` |
| `SYS_STUDY_ParsonsItem` | `CMP_BuiltinItemTypes` |
| `SYS_STUDY_ImageRegionItem` | `CMP_BuiltinItemTypes` |
| `SYS_STUDY_TimedDrill` | `CMP_BuiltinItemTypes`, `CMP_InputRecorder` |
| `SYS_STUDY_SkillInterleave` | `CMP_SessionBuilder` |
| `SYS_STUDY_CodeItem` | `CMP_BuiltinItemTypes`, `CMP_PythonRunner`, `CMP_FrameHost` |
| `SYS_STUDY_CodeSandbox` | `CMP_FrameHost`, `CMP_PythonRunner` |
| `SYS_STUDY_TestFeedback` | `CMP_BuiltinItemTypes`, `CMP_InputViews` |
| `SYS_STUDY_ToolEmbed` | `CMP_FrameHost`, `CMP_BuiltinItemTypes` |
| `SYS_STUDY_StateCheck` | `CMP_GradeService`, `CMP_PluginHost` |
| `SYS_STUDY_AudioGraderPlugin` | `CMP_PluginHost`, `CMP_GradeService`, `CMP_InputViews` |
| `SYS_STUDY_FileInput` | `CMP_InputViews`, `CMP_InputRecorder` |
| `SYS_STUDY_MediaCompare` | `CMP_TrackingViews` |
| `SYS_STUDY_Rubric` | `CMP_GradeService`, `CMP_InputViews` |
| `SYS_STUDY_SelfGradeAtOnce` | `CMP_GradeService`, `CMP_Scheduler` |
| `SYS_STUDY_AgentGrade` | `CMP_GradeService`, `CMP_Records`, `CMP_TrackingViews` |
| `SYS_STUDY_ReviewQueue` | `CMP_Records` |
| `SYS_STUDY_PracticeTask` | `CMP_BuiltinItemTypes`, `CMP_InputRecorder` |
| `SYS_STUDY_MetricSeries` | `CMP_Progress`, `CMP_TrackingViews` |
| `SYS_STUDY_PluginKit` | `CMP_PluginKit` |
| `SYS_STUDY_PluginInstall` | `CMP_PluginHost`, `CMP_PluginKit` |
| `SYS_STUDY_ProgressSeries` | `CMP_Progress`, `CMP_TrackingViews` |
| `SYS_STUDY_ProgressFromRecords` | `CMP_Progress` |
| `SYS_STUDY_PredictedRetention` | `CMP_Progress`, `CMP_Scheduler` |
| `SYS_STUDY_TimeTarget` | `CMP_PathService`, `CMP_Planner` |
| `SYS_STUDY_ActiveTime` | `CMP_TimeTracker`, `CMP_WebShell` |
| `SYS_STUDY_TimeDetails` | `CMP_TimeTracker`, `CMP_TrackingViews` |
| `SYS_STUDY_TaskEstimates` | `CMP_Planner` |
| `SYS_STUDY_RoadmapFit` | `CMP_Planner` |
| `SYS_STUDY_RetentionFromBudget` | `CMP_Planner` |
| `SYS_STUDY_NewContentFromCapacity` | `CMP_Planner` |
| `SYS_STUDY_BacklogOrder` | `CMP_Planner` |
| `SYS_STUDY_LoadBalance` | `CMP_Planner` |
| `SYS_STUDY_DeadlineNeed` | `CMP_Planner` |
| `SYS_STUDY_DeadlineAlert` | `CMP_Planner`, `CMP_TrackingViews` |
| `SYS_STUDY_RoadmapView` | `CMP_TrackingViews`, `CMP_Planner` |
| `SYS_STUDY_SubjectRecordApi` | `CMP_Records` |
| `SYS_STUDY_LearnerRecordApi` | `CMP_Records` |
| `SYS_STUDY_AgentItems` | `CMP_ItemBank`, `CMP_SessionBuilder` |
| `SYS_STUDY_RecordsSince` | `CMP_Records` |

## 4. Checks

Slice 1 adds a test that reads the system requirements and this document, and fails when:

1. a system requirement has no component;
2. a component has no system requirement;
3. a component in a table is not in the component list.

The same script checks that each system requirement is in at least one slice of [implementation-slices.md](implementation-slices.md).
The same check, run on this version on 2026-12-06, gave: 123 system requirements, 33 components, no requirement without a component, no component without a requirement.
