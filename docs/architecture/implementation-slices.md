# Implementation slices

Each slice ships alone: it has its own tests, it leaves the existing installation working, and the learner can use what it adds.
The order starts with a **screen design step** (slice 0), then the foundation with the app shell, then the **plugin kit**, so that every later practice feature is built on the plugin contracts and proves them.
The app shell of slice 1 has the navigation, the layout and an empty page for each section. Each later slice fills its sections.
Each slice traces to the system requirements that it delivers and to the acceptance scenarios (`VAL_STUDY_*`) of the [stakeholder requirements](../requirements/stakeholder-requirements.md#4-acceptance-scenarios) that it moves forward.

```mermaid
flowchart TB
    s0[0 Screen design: mockups and design system, approved by the learner] --> s1[1 Foundation and app shell]
    s1 --> s2[2 Plugin kit and plugin host]
    s2 --> s3[3 Document sources and structure]
    s3 --> s4[4 Audio and video sources]
    s3 --> s5[5 Search and unit cards]
    s5 --> s6[6 Paths and items]
    s6 --> s7[7 Review sessions and Today]
    s7 --> s8[8 Phone access and narration]
    s7 --> s9[9 Inputs and unit recall]
    s9 --> s10[10 Time and progress]
    s10 --> s11[11 Planner]
    s10 --> s12[12 Records for the agent]
    s12 --> s13[13 Code practice and rubrics]
    s13 --> s14[14 Tools and structured practice]
    s7 --> s15[15 Formulas, figures and renderers]
    s9 --> s16[16 Audio grader host]
    s14 --> s17[17 Switch and storage copy of the existing installation]
```

## Slices

| # | Slice | Delivers | Acceptance (automatic tests) | System requirements | Acceptance scenarios | After |
|---|---|---|---|---|---|---|
| 0 | Screen design | Mockups of the main screens of the [concept of operations](../concept/concept-of-operations.md#2-section-map) (Today, Read, Listen, Review cards, Record recall, an item view with a frame, Practice, Progress, Plan, Corpus, Path setup) for the computer and the phone; a small design system: colors, type, spacing, components (cards, buttons, item frame, feedback, charts) and navigation for the computer and the phone. Output: one HTML file per screen and a design-system page in `docs/design/` | The learner approves the mockups and the design system before slice 1 starts; each mockup fits 360 CSS pixels | none delivered; it prepares `SYS_STUDY_PhoneLayout`, `SYS_STUDY_WideBlocks` and the section views of [web-interface.md](web-interface.md). The design step may revisit [decision 0019](../decisions/0019-web-stack.md) | `VAL_STUDY_PhoneSession` (layout), all browser checks of the scenarios | none |
| 1 | Foundation and app shell | App shell from the approved design: navigation for the computer and the phone, layout, an empty page for each section, design tokens as CSS variables; `organon` package next to `pscpp/`; `organon serve`; loopback bind; subject store with migrations and backup; operation registry, OpenAPI, error shape; job table; the existing database registered as a subject and read through views (phase A); the trace check test | Start command serves the API; bind address is 127.0.0.1; OpenAPI lists each operation; a bad request gets each field error; view row counts equal the existing tables; trace check passes; each section page opens from the navigation and fits 360 pixels | `SYS_STUDY_PhoneLayout`, `SYS_STUDY_InstallFromRepo`, `SYS_STUDY_SingleCommandStart`, `SYS_STUDY_LocalData`, `SYS_STUDY_LoopbackServer`, `SYS_STUDY_ApiOperations`, `SYS_STUDY_ApiDescription`, `SYS_STUDY_ApiValidation` | `VAL_STUDY_SetUpPathWithAgent` (install step) | 0 |
| 2 | Plugin kit and plugin host | Contracts v1 of the six kinds; templates; `organon plugin new`, `check`, `pack`; offline test tool with the headless browser; plugin host and workers; frame host with the sandbox and the message protocol; grade library; `install_plugin`, `enable_plugin`, `get_item_types`; the item types `flashcard`, `choice`, `typed-answer` moved onto the contract | Each template passes `organon plugin check` offline; a broken copy fails with the named check; `install_plugin` rejects it with the same errors; an installed plugin is enabled for one path only; a frame cannot reach the API or the network | `SYS_STUDY_PluginKit`, `SYS_STUDY_PluginInstall`, `SYS_STUDY_ItemTypePlugin`, `SYS_STUDY_ItemTypeCatalog`, `SYS_STUDY_PartialScore`, `SYS_STUDY_GraderFeedback`, `SYS_STUDY_DeviceNeeds` | `VAL_STUDY_PracticeWithFeedback` (contract part) | 1 |
| 3 | Document sources and structure | `add_source` (URL, file), raw corpus, origin; `pdf`, `pptx`, `epub`, `html`, `text` ingestors on the ingestor contract; structure detection, size rules, stable ids, edits, ingestion report; `get_outline`, `get_unit`; Corpus section; the extraction test that chooses the default PDF ingestor | Fixture sources give the expected unit trees and locators; the same file twice gives one source; a stored edit survives a new detection; the report lists pages without text | `SYS_STUDY_SourceDownload`, `SYS_STUDY_RawCorpus`, `SYS_STUDY_OriginRecord`, `SYS_STUDY_TextExtraction`, `SYS_STUDY_UnitSplit`, `SYS_STUDY_SourceFormats`, `SYS_STUDY_IngestReport`, `SYS_STUDY_StructureEdit`, `SYS_STUDY_CorpusOutline`, `SYS_STUDY_UnitRead`, `SYS_STUDY_CorpusView` | `VAL_STUDY_SetUpPathWithAgent` | 1, 2 |
| 4 | Audio and video sources | `media` ingestor with faster-whisper, media chapters and topic cuts; downloads through `yt-dlp`; Watch section with spans, speed and last position | A fixture audio gives timed passages and leaf units; the Watch section plays a unit from its start to its end time | `SYS_STUDY_TextExtraction`, `SYS_STUDY_MediaSection` | `VAL_STUDY_SetUpPathWithAgent`, `VAL_STUDY_PhoneSession` | 3 |
| 5 | Search and unit cards | Retrieval test and embedding model choice; index with the prefix; `search`, `related_units`, `verify_citation`, `put_unit_card` | The retrieval test report; known queries return the expected passage in the top 8; a wrong quote gets `citation_mismatch` with the best position; results are cut to the size limit | `SYS_STUDY_CorpusSearch`, `SYS_STUDY_SearchResultSize`, `SYS_STUDY_RelatedUnits`, `SYS_STUDY_VerifyCitation`, `SYS_STUDY_UnitCard` | `VAL_STUDY_SetUpPathWithAgent`, `VAL_STUDY_ItemTracesToSource` | 3 |
| 6 | Paths and items | Path schema; `put_path` with versions; goal, deadline, time target, groups; active path; Path setup section; `add_items` with citation check; source link view; narration and voice settings stored | A valid path shows in the browser; an invalid one returns each error with its JSON pointer; a new version keeps the inputs and schedules of the items that stay; an item with a wrong quote is rejected; the source link shows the unit and its origin | `SYS_STUDY_PathSchema`, `SYS_STUDY_PathAccept`, `SYS_STUDY_PathErrors`, `SYS_STUDY_PathUpdate`, `SYS_STUDY_PathGoal`, `SYS_STUDY_PathUnits`, `SYS_STUDY_PathChoice`, `SYS_STUDY_PathSettingsView`, `SYS_STUDY_TimeTarget`, `SYS_STUDY_ItemSourceLink`, `SYS_STUDY_ItemCitationCheck`, `SYS_STUDY_AgentItems`, `SYS_STUDY_SourceLinkView`, `SYS_STUDY_VoiceSettings` | `VAL_STUDY_GoalShapesPath`, `VAL_STUDY_ItemTracesToSource`, `VAL_STUDY_SetUpPathWithAgent` | 2, 3, 5 |
| 7 | Review sessions and Today | FSRS for items with desired retention and the deadline cap; graded rating; relearning in the session; session builder per device with groups; Today, Read and Review cards sections; render pipeline; phone layout; feedback after each answer | After three "good" ratings each interval is longer than the one before; a wrong card comes back in the session; the first item shows in 2 s or less on a throttled phone profile; each page fits 360 pixels; wide blocks scroll | `SYS_STUDY_ItemFsrs`, `SYS_STUDY_RecallFirst`, `SYS_STUDY_DesiredRetention`, `SYS_STUDY_GradedRating`, `SYS_STUDY_RelearningCriterion`, `SYS_STUDY_DeadlineCap`, `SYS_STUDY_ConfusableInterleave`, `SYS_STUDY_CardSection`, `SYS_STUDY_SessionPrebuild`, `SYS_STUDY_SessionStart`, `SYS_STUDY_StudyOffline`, `SYS_STUDY_ReadSection`, `SYS_STUDY_RichText`, `SYS_STUDY_WideBlocks`, `SYS_STUDY_PhoneLayout`, `SYS_STUDY_ExercisesAndTests`, `SYS_STUDY_AnswerFeedback`, `SYS_STUDY_InputRecord` | `VAL_STUDY_SpacedReview`, `VAL_STUDY_PhoneSession` | 2, 6 |
| 8 | Phone access and narration | Tailscale instructions and the refusal of agent writes through it; text-to-speech engine and cache; speech ahead of sessions; Listen section | A request with the Tailscale identity headers cannot write; each narration of tomorrow has its speech file before the session; Listen plays with the text and the source link | `SYS_STUDY_PrivateNetworkAccess`, `SYS_STUDY_NarrationText`, `SYS_STUDY_LocalSpeech`, `SYS_STUDY_SpeechAhead`, `SYS_STUDY_NarrationPlayback` | `VAL_STUDY_PhoneSession` | 7 |
| 9 | Inputs and unit recall | Spoken and written recall; transcription of recalls; idea units; FSRS for units; Write and Debate; confidence; pretests; history; weak points; flags | A recall stores the marked idea units as the score and schedules the unit; two attempts show side by side; the most wrong items rank first; a flagged item leaves the scores; a pretest answer does not change the schedule | `SYS_STUDY_AudioRecall`, `SYS_STUDY_IdeaUnitRecall`, `SYS_STUDY_UnitMemoryModel`, `SYS_STUDY_WrittenInput`, `SYS_STUDY_ConfidenceRating`, `SYS_STUDY_Pretest`, `SYS_STUDY_InputHistory`, `SYS_STUDY_WeakPoints`, `SYS_STUDY_ItemFlag` | `VAL_STUDY_InputsStoredAndCompared`, `VAL_STUDY_FreeDebate` | 7 |
| 10 | Time and progress | Heartbeats and active time; time details; score per week; predicted retention; calibration | Fixture inputs over 3 weeks give the expected score per week; hidden pages add no time; each value equals a query over the rows | `SYS_STUDY_ActiveTime`, `SYS_STUDY_TimeDetails`, `SYS_STUDY_ProgressSeries`, `SYS_STUDY_ProgressFromRecords`, `SYS_STUDY_PredictedRetention`, `SYS_STUDY_Calibration` | `VAL_STUDY_ProgressOverTime` | 7, 9 |
| 11 | Planner | Task estimates; workload simulation; retention and new work from the available time; backlog order; load balance; deadline need and warning; roadmap; fit of FSRS parameters | 14 days of 15 minutes against a 30-minute target give a roadmap of 15 minutes and no warning; a 60-day deadline with too little time gives the warning and the needed minutes; the same records give the same plan | `SYS_STUDY_TaskEstimates`, `SYS_STUDY_RoadmapFit`, `SYS_STUDY_RetentionFromBudget`, `SYS_STUDY_NewContentFromCapacity`, `SYS_STUDY_BacklogOrder`, `SYS_STUDY_LoadBalance`, `SYS_STUDY_DeadlineNeed`, `SYS_STUDY_DeadlineAlert`, `SYS_STUDY_RoadmapView`, `SYS_STUDY_SubjectParameters` | `VAL_STUDY_ShortfallRestructures`, `VAL_STUDY_DeadlineWarning` | 10 |
| 12 | Records for the agent | Subject record, learner record, records since a time, flag handling; `AGENT_GUIDE.md` complete | An agent reads the corpus, goal, inputs and progress; items that it adds on weak points are in the next prepared session; each operation that the guide names exists in the OpenAPI description | `SYS_STUDY_SubjectRecordApi`, `SYS_STUDY_LearnerRecordApi`, `SYS_STUDY_RecordsSince`, `SYS_STUDY_AgentGuide` | `VAL_STUDY_AgentReadsRecords` | 6, 9, 10 |
| 13 | Code practice and rubrics | `python-wasm` runner built with the plugin kit; `code-exercise` item type with the editor; file inputs (photo, drawing, recording, video, MIDI); rubric self-grade; review queue; agent grade; media next to the reference | The runner passes its kit checks, endless loops time out and network calls fail; each visible test result and the hidden count show; the self-grade schedules at once with the agent disconnected; the agent grade shows next to the self-grade | `SYS_STUDY_CodeItem`, `SYS_STUDY_CodeSandbox`, `SYS_STUDY_TestFeedback`, `SYS_STUDY_FileInput`, `SYS_STUDY_MediaCompare`, `SYS_STUDY_Rubric`, `SYS_STUDY_SelfGradeAtOnce`, `SYS_STUDY_AgentGrade`, `SYS_STUDY_ReviewQueue` | `VAL_STUDY_PracticeWithFeedback` | 2, 7, 12 |
| 14 | Tools and structured practice | `tool-task` item type; the circuit board tool built with the plugin kit; `numeric`, `symbolic`, `steps`, faded examples, Parsons, image regions, timed drills, templates with variants, skill groups, item media; practice tasks and metric series | The circuit board passes its kit checks and its worker checks reject a changed probe value; each item type passes its grade fixtures; a template gives new values each review with one FSRS state; a metric shows against its target | `SYS_STUDY_ToolEmbed`, `SYS_STUDY_StateCheck`, `SYS_STUDY_NumericAnswer`, `SYS_STUDY_SymbolicAnswer`, `SYS_STUDY_ItemVariants`, `SYS_STUDY_StepItems`, `SYS_STUDY_FadedExamples`, `SYS_STUDY_ParsonsItem`, `SYS_STUDY_ImageRegionItem`, `SYS_STUDY_TimedDrill`, `SYS_STUDY_SkillInterleave`, `SYS_STUDY_ItemMedia`, `SYS_STUDY_PracticeTask`, `SYS_STUDY_MetricSeries` | `VAL_STUDY_PracticeWithFeedback` | 2, 7, 13 |
| 15 | Formulas, figures and renderers | `pdf-docling` ingestor with formula enrichment; figures with regions and captions; renderer plugins for fenced blocks | A fixture page with formulas gives LaTeX; figures link to their units; a fenced block with a renderer plugin shows in a frame; without one it shows as code | `SYS_STUDY_FormulaExtraction`, `SYS_STUDY_UnitFigures`, `SYS_STUDY_RichText` | `VAL_STUDY_SetUpPathWithAgent`, `VAL_STUDY_ItemTracesToSource` | 3, 7 |
| 16 | Audio grader host | Audio grader contract in the host and the grade service; the kit fixture grader; errors shown at their times on the recording | The fixture grader passes its kit checks; a fixture recording shows each error at its time | `SYS_STUDY_AudioGraderPlugin` | none names it; verified by the kit fixture test | 2, 9 |
| 17 | Switch and storage copy of the existing installation | The new interface on the main port; phase C copy, one group of tables per release, with compatibility views ([migration.md](migration.md)) | Per group: counts and checksums equal; ids unique; existing routes pass through the compatibility views; a row written through a compatibility view is read back through each dependent existing view | none: this is the migration constraint, not a requirement | `VAL_STUDY_PhoneSession` and `VAL_STUDY_SpacedReview` run on the copied data | 14 |

## Coverage

| Check | Result on 2026-12-06 |
|---|---|
| Each system requirement is in at least one slice | Yes: 123 of 123 |
| Each slice has at least one system requirement or a stated reason | Yes |
| Each acceptance scenario is moved forward by at least one slice | Yes: all 12 scenarios |
| The plugin kit comes before the first practice feature | Yes: slice 2, before slices 13, 14 and 16 |
| The screens are designed and approved before code | Yes: slice 0, before slice 1 |

A scenario passes end to end when its last slice ships:

| Acceptance scenario | Passes after slice |
|---|---|
| `VAL_STUDY_SetUpPathWithAgent` | 6 (with audio and video from 4) |
| `VAL_STUDY_GoalShapesPath` | 6 |
| `VAL_STUDY_ItemTracesToSource` | 6 |
| `VAL_STUDY_SpacedReview` | 7 |
| `VAL_STUDY_PhoneSession` | 8 |
| `VAL_STUDY_InputsStoredAndCompared` | 9 |
| `VAL_STUDY_FreeDebate` | 9 |
| `VAL_STUDY_ProgressOverTime` | 10 |
| `VAL_STUDY_ShortfallRestructures` | 11 |
| `VAL_STUDY_DeadlineWarning` | 11 |
| `VAL_STUDY_AgentReadsRecords` | 12 |
| `VAL_STUDY_PracticeWithFeedback` | 13 |

## Decisions for the learner

1. **Name and license.** Decided on 2026-12-06: the project is Organon (package and command `organon`), under Apache-2.0 ([decision 0023](../decisions/0023-name-organon-and-apache-license.md)).
2. **Trust of server code in plugins.** Decided on 2026-12-06: a plugin with a server part needs a confirmation of the learner in the web interface. Until the learner confirms it, `enable_plugin` refuses it ([decision 0016](../decisions/0016-plugin-isolation.md)). Step S02D of the [roadmap](../roadmap/README.md) builds it.
3. **Large optional packages.** Decided on 2026-12-06: Docling, the FSRS optimizer and PyTorch install only when a subject needs them, as the optional extras `docling` and `optimizer`. The default install does not include them ([decision 0024](../decisions/0024-large-packages-on-demand.md)).
4. **Existing subject and unit recall.** Decided on 2026-12-06: the existing subject keeps its current agenda, also after the switch, until the learner asks to move it to the FSRS unit recall ([decision 0004](../decisions/0004-evolve-in-place-with-views.md)).
5. **Switch date.** Open. When should the new interface take the main port? The design works with the existing data behind views for as long as needed.
