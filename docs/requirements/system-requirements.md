# System requirements

Status: proposal for review. Date: 2026-12-06.

Each system requirement derives from one or more stakeholder requirements in [stakeholder-requirements.md](stakeholder-requirements.md).
Each requirement is one EARS statement.

## Glossary

| Term | Meaning |
|---|---|
| Platform | The study platform in this repository: the server, the web interface and the API. |
| Agent | The AI agent that the learner uses. |
| Source | One book, PDF, web page, audio file, course or video that the learner or the agent adds. |
| Corpus | All the sources of one subject, as raw files and as extracted text. |
| Unit | One part of a source that the platform stores, shows, searches and links as one piece: a section of a document or a time range of a recording. A unit has its content, its title, its exact source location (file and page range, or file and time range) and its parent unit. The content is text with figures, formulas, code and tables. Units nest: a chapter unit contains its section units. |
| Leaf unit | A unit without child units. The leaf unit is the unit of study: a learning path lists it, a review cycle schedules it and a recall scores it. |
| Passage | One short piece of the text of a unit, in reading order: a paragraph of a document or a segment of a transcript. A passage has its id and its locator (page and line, or start and end time). |
| Unit card | A short description of a unit that the agent writes: its summary, its key terms, its prerequisite units and its citations of passages. |
| Learning item | One card, question, exercise or practice task that tests the content of one or more units. Each learning item has an item type. |
| Item type | A plugin that defines one kind of learning item: its body schema, its answer schema, its input schema, its view component and its grade function. |
| Plugin | A part that the learner or the agent installs to add one item type, one renderer, one source ingestor, one code runner, one tool or one grader, through a contract that the platform defines. |
| Rubric | A list of criteria for open work, each with its weight and its levels, each level with a description. |
| Self-grade | The grade that the learner gives to an input, by rating or with a rubric. |
| Agent grade | The grade that the agent writes for an input through the API, after the session. |
| Learning path | An ordered list of units and learning items that a goal needs, with the goal, an optional deadline and the time target. |
| Input | One thing that the learner gives: an answer, a recording, a text, a rating, a file, a photo, a drawing, a video, code or the state of a tool. |

Example: a Spanish grammar book is a source. Its chapter 4, "The past tenses", is a unit. Section 4.2, "Preterite of regular verbs", on PDF pages 58 to 61, is a leaf unit with chapter 4 as its parent. The card "hablar, yo, preterite → hablé" is a learning item linked to section 4.2.

Example of practice: in a programming book, the section "Loops" is a leaf unit. The exercise "write a function that sums a list", with its tests, is a learning item of the code item type. The code that the learner writes is the input.

Verification methods: **T** test (automatic and offline), **D** demonstration, **I** inspection, **A** analysis.

Requirements marked **(gap study)** come from the domain gap study of 2026-12-06, capabilities C1 to C11.
Requirements marked **(concept)** come from the gaps G1 to G8 in the [concept of operations](../concept/concept-of-operations.md#52-gaps).

Requirements marked **(plugin kit)** come from the decision of the learner on 2026-12-06: an agent builds new learning tools as plugins, proves them offline and installs them through the API.

Requirements marked **(research)** come from the learning research report (`assistant-learning-sota/report.md`, 2026-12-06).
The mark gives the report section.
The user can accept or remove each of them.

## 1. Overview

```mermaid
flowchart TB
    access[Installation and access] --> corpus[Corpus]
    corpus --> path[Learning path and scheduling]
    path --> study[Study sections]
    study --> input[Input sections and records]
    input --> practice[Practice sections and item types]
    practice --> progress[Progress and time]
    progress --> path
    input --> agent[Records for the agent]
    agent --> path
```

## 2. Installation and access

| Id | Requirement | Derives from | Verification |
|---|---|---|---|
| `SYS_STUDY_InstallFromRepo` | The platform shall install from a clone of its GitHub repository with the documented install command. | `REQ_STUDY_LocalInstall` | D |
| `SYS_STUDY_SingleCommandStart` | The platform shall start its server and its web interface on the computer of the learner with one command. | `REQ_STUDY_LocalInstall` | D |
| `SYS_STUDY_LocalData` | The platform shall store the corpus and the records of the learner in files on the computer of the learner. | `REQ_STUDY_LocalInstall`, `REQ_STUDY_LearnerRecord` | I, T |
| `SYS_STUDY_LoopbackServer` | The server shall listen on the loopback address of the computer. | `REQ_STUDY_PhoneAccess` | T |
| `SYS_STUDY_PrivateNetworkAccess` | The platform shall document the command that publishes the web interface on the private network (VPN) of the learner. | `REQ_STUDY_PhoneAccess` | D |
| `SYS_STUDY_PhoneLayout` | The web interface shall fit the width of each page in a screen of 360 CSS pixels. | `REQ_STUDY_PhoneAccess`, `REQ_STUDY_StudySections` | T |
| `SYS_STUDY_ApiOperations` | The platform shall provide an HTTP API with operations to add sources, structure the corpus, write learning paths, add learning items and read the records. | `REQ_STUDY_AgentApi` | T |
| `SYS_STUDY_ApiDescription` | The platform shall publish an OpenAPI description of each API operation, with its input schema and its output schema. | `REQ_STUDY_AgentApi` | T |
| `SYS_STUDY_ApiValidation` | If an API request breaks its input schema, then the platform shall reject the request and return each error with the field and a message. | `REQ_STUDY_AgentApi` | T |
| `SYS_STUDY_AgentGuide` | The repository shall contain a plain-text guide that tells any agent the API steps to collect a corpus and to write a learning path. | `REQ_STUDY_AgentApi` | I |

## 3. Corpus

These requirements state what the corpus processing gives the agent.
The processing and retrieval technique is selected in the architecture: [corpus-pipeline.md](../architecture/corpus-pipeline.md).

| Id | Requirement | Derives from | Verification |
|---|---|---|---|
| `SYS_STUDY_SourceDownload` | The platform shall provide tools that download a source from a URL or import it from a local file, for books, PDFs, audio, courses and videos. | `REQ_STUDY_CollectCorpus` | T |
| `SYS_STUDY_RawCorpus` | The platform shall keep each source file unchanged in the raw corpus of its subject. | `REQ_STUDY_CollectCorpus` | T |
| `SYS_STUDY_OriginRecord` | When a source enters the corpus, the platform shall record its title, its type, its URL or file path, the date of entry and a hash of its content. | `REQ_STUDY_SourceOrigin` | T |
| `SYS_STUDY_TextExtraction` | The platform shall extract the text of each source type: the text of documents with page numbers, and a transcript with time stamps for audio and video. | `REQ_STUDY_StructureCorpus` | T |
| `SYS_STUDY_UnitSplit` | The platform shall split the text of each source into units, each with its text, its title, its exact source location and its parent unit. | `REQ_STUDY_StructureCorpus` | T |
| `SYS_STUDY_CorpusOutline` | The API shall return the outline of a subject or of a source as a tree of units, each with its id, its title, its source location, its size and, where it exists, its unit card. | `REQ_STUDY_StructureCorpus`, `REQ_STUDY_AgentApi` | T |
| `SYS_STUDY_UnitRead` | The API shall return the full text of a unit in reading order, with the id and the locator of each passage. | `REQ_STUDY_StructureCorpus`, `REQ_STUDY_AgentApi`, `REQ_STUDY_TraceToSource` | T |
| `SYS_STUDY_CorpusSearch` | The API shall provide a search over the corpus that takes a query and returns the matching units in rank order, each with its text, its source and its exact source location. | `REQ_STUDY_StructureCorpus`, `REQ_STUDY_AgentApi` | T |
| `SYS_STUDY_UnitCard` | When the agent writes a unit card through the API, the platform shall store its summary, its key terms, its prerequisite units and its citations with the unit, and shall return a typed error for each citation that fails verification. | `REQ_STUDY_StructureCorpus`, `REQ_STUDY_AgentApi` | T |
| `SYS_STUDY_RelatedUnits` | The API shall return, for a unit, the units of the other sources with related content, each with a score. | `REQ_STUDY_StructureCorpus`, `REQ_STUDY_AgentApi` | T |
| `SYS_STUDY_VerifyCitation` | When the agent sends a passage id and a quote through the API, the platform shall return whether the quote matches the text of that passage, and the position of the best match. | `REQ_STUDY_TraceToSource`, `REQ_STUDY_AgentApi` | T |
| `SYS_STUDY_SearchResultSize` | The platform shall limit the text of each search result to a configured size, 1,000 tokens by default, so that the results fit the context of an agent. | `REQ_STUDY_StructureCorpus`, `REQ_STUDY_AgentApi` | T |
| `SYS_STUDY_FormulaExtraction` (gap study) | When the platform extracts the text of a source, the platform shall keep each formula as LaTeX and each table as a table. | `REQ_STUDY_StructureCorpus` | T |
| `SYS_STUDY_UnitFigures` (gap study) | The platform shall extract the figures of each document source as image files, each with its page, its region and its caption, and shall link each figure to its unit. | `REQ_STUDY_StructureCorpus` | T |
| `SYS_STUDY_SourceFormats` (gap study) | The platform shall accept an ingestor plugin for each new source format, and each ingestor shall return units, passages and figures. | `REQ_STUDY_CollectCorpus`, `REQ_STUDY_StructureCorpus` | T |
| `SYS_STUDY_IngestReport` (concept) | When the platform finishes the structure of a source, the API shall return an ingestion report with the structure origin, the unit count, the unit sizes, the pages without text and each warning. | `REQ_STUDY_StructureCorpus`, `REQ_STUDY_AgentApi` | T |
| `SYS_STUDY_StructureEdit` (concept) | When the agent splits, merges, renames or moves a unit through the API, the platform shall store the change with its reason, keep it over a later detection, and map each old unit id to its new unit ids. | `REQ_STUDY_StructureCorpus`, `REQ_STUDY_AgentApi` | T |
| `SYS_STUDY_CorpusView` (concept) | The web interface shall show the sources of a subject, each with its origin and its unit tree. | `REQ_STUDY_SourceOrigin`, `REQ_STUDY_StructureCorpus` | T |
| `SYS_STUDY_ItemSourceLink` | The platform shall store with each learning item the unit and the position in the source that the item comes from. | `REQ_STUDY_TraceToSource` | T |
| `SYS_STUDY_SourceLinkView` | When the learner opens the source link of a learning item, the web interface shall show the text of the unit and the origin of its source. | `REQ_STUDY_TraceToSource`, `REQ_STUDY_SourceOrigin` | T |
| `SYS_STUDY_ItemCitationCheck` (concept) | If a learning item that the agent adds has a citation whose quote does not match its passage, then the platform shall reject the item and return a typed error for that citation. | `REQ_STUDY_TraceToSource`, `REQ_STUDY_AgentApi` | T |

## 4. Learning path and scheduling

| Id | Requirement | Derives from | Verification |
|---|---|---|---|
| `SYS_STUDY_PathSchema` | The platform shall define the learning-path format with a versioned JSON Schema. | `REQ_STUDY_PathFormat` | I, T |
| `SYS_STUDY_PathAccept` | When the agent submits a learning path that matches the schema, the platform shall store it and show it in the web interface. | `REQ_STUDY_PathFormat` | T |
| `SYS_STUDY_PathErrors` | If a submitted learning path breaks the schema, then the platform shall reject it and report each error with its location and a message. | `REQ_STUDY_PathFormat` | T |
| `SYS_STUDY_PathUpdate` | When the agent submits a new version of a learning path, the platform shall keep the inputs and the review state of each learning item that stays in the path. | `REQ_STUDY_PathFormat`, `REQ_STUDY_LearnerRecord` | T |
| `SYS_STUDY_PathGoal` | The platform shall store with each learning path its goal and, where the learner gives one, its deadline. | `REQ_STUDY_GoalShapedPath`, `REQ_STUDY_DeadlineWarning` | T |
| `SYS_STUDY_PathUnits` | The platform shall store each learning path as an ordered list of the units that its goal needs, and shall show in the path the units of that list. | `REQ_STUDY_GoalShapedPath` | T |
| `SYS_STUDY_PathChoice` | The platform shall keep more than one learning path over one corpus, and shall let the learner choose the active path. | `REQ_STUDY_GoalShapedPath` | T |
| `SYS_STUDY_PathSettingsView` (concept) | The web interface shall show each learning path with its goal and its units, and shall let the learner change its deadline, its time target and its voice settings. | `REQ_STUDY_GoalShapedPath`, `REQ_STUDY_TimeTarget` | T |
| `SYS_STUDY_ItemFsrs` | The platform shall schedule the reviews of each learning item with the FSRS memory model. | `REQ_STUDY_ValidatedTechniques` | T |
| `SYS_STUDY_RecallFirst` | When a review starts, the platform shall ask the learner to recall the answer before it shows the answer. | `REQ_STUDY_ValidatedTechniques` | T |
| `SYS_STUDY_DesiredRetention` (research) | The platform shall schedule the learning items of a path to a desired retention, 0.90 by default, in the range 0.80 to 0.95. | `REQ_STUDY_ValidatedTechniques` | T |
| `SYS_STUDY_SubjectParameters` (research) | When a subject has the configured minimum number of reviews, the platform shall fit the FSRS parameters of that subject from its review history, and shall fit them again at the configured period. | `REQ_STUDY_ValidatedTechniques` | T |
| `SYS_STUDY_GradedRating` (research) | When the learner answers a graded learning item, the platform shall give FSRS the rating 1 for a wrong answer and the rating 3 for a correct answer, and shall map a partial score with `SYS_STUDY_PartialScore`. | `REQ_STUDY_ValidatedTechniques` | T |
| `SYS_STUDY_RelearningCriterion` (research) | When the learner answers a learning item wrongly, the platform shall show the item again later in the same session until the learner recalls it correctly the configured number of times (default: 3 for a new item, 1 for a reviewed item). | `REQ_STUDY_ValidatedTechniques` | T |
| `SYS_STUDY_UnitMemoryModel` (research) | The platform shall schedule the recall review of each unit with an FSRS memory state, with the idea-unit recall score of the learner mapped to the FSRS rating. | `REQ_STUDY_ValidatedTechniques` | T |
| `SYS_STUDY_DeadlineCap` (research) | Where a learning path has a deadline, the platform shall limit each review interval to the days left before the deadline. | `REQ_STUDY_ValidatedTechniques`, `REQ_STUDY_DeadlineWarning` | T |
| `SYS_STUDY_ConfusableInterleave` (research) | Where the learning path marks a group of units as confusable, the platform shall mix the learning items of that group in one review session, and shall keep the other learning items in the order of the scheduler. | `REQ_STUDY_ValidatedTechniques`, `REQ_STUDY_StudySections` | T |

Research sources: `SYS_STUDY_DesiredRetention` and `SYS_STUDY_SubjectParameters` §1 item 2 and §4.1; `SYS_STUDY_GradedRating` §1 item 5 and §4.1; `SYS_STUDY_RelearningCriterion` §1 item 6 and §7.2; `SYS_STUDY_UnitMemoryModel` and `SYS_STUDY_DeadlineCap` §1 item 3 and §4.2; `SYS_STUDY_ConfusableInterleave` §1 item 7 and §7.2.

## 5. Study sections

| Id | Requirement | Derives from | Verification |
|---|---|---|---|
| `SYS_STUDY_ReadSection` | The web interface shall show the text of each unit in a read section. | `REQ_STUDY_StudySections` | T |
| `SYS_STUDY_RichText` (gap study) | The platform shall store the text of units, learning items and answers as Markdown with math, code, tables and fenced blocks, and the web interface shall render each fenced block with the renderer registered for its language. | `REQ_STUDY_StudySections`, `REQ_STUDY_StructureCorpus` | T |
| `SYS_STUDY_WideBlocks` (gap study) | Where a rendered block is wider than the screen, the web interface shall scroll the block sideways and keep the page width at 360 CSS pixels. | `REQ_STUDY_PhoneAccess`, `REQ_STUDY_StudySections` | T |
| `SYS_STUDY_ItemMedia` (gap study) | The platform shall accept, in each learning item, references to images, image regions, audio ranges, video ranges and 3D models of the corpus, and the web interface shall show them with the item. | `REQ_STUDY_StudySections`, `REQ_STUDY_PracticeSkills` | T |
| `SYS_STUDY_MediaSection` | The web interface shall play the audio and the video of each unit from its start time to its end time, with speed control and the last position of the learner. | `REQ_STUDY_StudySections` | T |
| `SYS_STUDY_NarrationText` | When the agent submits the narration text of a learning item through the API, the platform shall store the text with its learning item and its source unit. | `REQ_STUDY_StudySections`, `REQ_STUDY_ReadyAhead`, `REQ_STUDY_AgentApi` | T |
| `SYS_STUDY_LocalSpeech` | The platform shall convert each narration text into natural speech with a text-to-speech model that runs on the computer of the learner. | `REQ_STUDY_StudySections` | T |
| `SYS_STUDY_SpeechAhead` | The platform shall generate the speech for the narration texts of the prepared sessions before each session starts. | `REQ_STUDY_ReadyAhead` | T |
| `SYS_STUDY_NarrationPlayback` | The listen section of the web interface shall play the generated speech on the computer and on the phone, with its narration text and the link to its source unit. | `REQ_STUDY_StudySections`, `REQ_STUDY_TraceToSource` | T, D |
| `SYS_STUDY_VoiceSettings` | The platform shall store the voice and the language of the narration as settings of each learning path. | `REQ_STUDY_StudySections` | T |
| `SYS_STUDY_CardSection` | The web interface shall show the due cards one at a time in a card review section. | `REQ_STUDY_StudySections`, `REQ_STUDY_ValidatedTechniques` | T |
| `SYS_STUDY_SessionPrebuild` | The platform shall build and store the sessions of the next day ahead of time, each with its learning items, their order and their media. | `REQ_STUDY_ReadyAhead` | T |
| `SYS_STUDY_SessionStart` | When the learner opens the next session, the web interface shall show its first learning item in 2 seconds or less. | `REQ_STUDY_ReadyAhead` | T |
| `SYS_STUDY_StudyOffline` | The platform shall run each study section and each input section while the agent is disconnected. | `REQ_STUDY_ReadyAhead` | T |

## 6. Input sections and records

| Id | Requirement | Derives from | Verification |
|---|---|---|---|
| `SYS_STUDY_AudioRecall` | The web interface shall record the spoken recall of the learner on the computer and on the phone, and the platform shall transcribe it on the computer of the learner. | `REQ_STUDY_InputSections` | T, D |
| `SYS_STUDY_IdeaUnitRecall` (research) | When the learner finishes a recall of a unit, the platform shall show the unit split into idea units, record the idea units that the learner marks as recalled, and give the count of marked idea units as the recall score. | `REQ_STUDY_InputSections`, `REQ_STUDY_ValidatedTechniques` | T |
| `SYS_STUDY_WrittenInput` | The web interface shall accept a written summary and a free debate as text, each linked to a unit. | `REQ_STUDY_InputSections` | T |
| `SYS_STUDY_ExercisesAndTests` | The platform shall run exercises and tests from the learning items of a path, and shall grade each answer with the grade function of its item type: a fixed rule, a check by a grader plugin, or a self-rating of the learner against a reference answer or a rubric. | `REQ_STUDY_InputSections` | T |
| `SYS_STUDY_AnswerFeedback` (research) | When the learner submits a graded answer, the platform shall show the correct answer and the link to its source unit. | `REQ_STUDY_InputSections`, `REQ_STUDY_TraceToSource` | T |
| `SYS_STUDY_ConfidenceRating` (research) | When the learner answers a test item, the platform shall record a confidence rating (sure or not sure) with the answer. | `REQ_STUDY_InputSections`, `REQ_STUDY_CompareInputs` | T |
| `SYS_STUDY_Pretest` (research) | When the learner starts a new unit, the platform shall offer a pretest on its learning items, and shall store the answers with the context "pretest", apart from the review schedule and the progress scores. | `REQ_STUDY_InputSections` | T |
| `SYS_STUDY_InputRecord` | When the learner gives an input, the platform shall store its kind, its content, its date and time, its duration, its learning item, its unit and its grade. | `REQ_STUDY_StructuredInput` | T |
| `SYS_STUDY_InputHistory` | The web interface shall show the inputs for one learning item or one unit in time order, each with its date and its source link, and shall show two chosen attempts side by side. | `REQ_STUDY_CompareInputs` | T |
| `SYS_STUDY_ItemFlag` (concept) | When the learner flags a learning item with a reason, the platform shall remove the item from the scores and from the sessions, and the API shall return the open flags until the agent marks each one handled. | `REQ_STUDY_StructuredInput`, `REQ_STUDY_LearnerRecord` | T |
| `SYS_STUDY_WeakPoints` | The platform shall rank the learning items of a unit by their count of wrong answers, and shall show the highest-ranked items as weak points. | `REQ_STUDY_CompareInputs` | T |
| `SYS_STUDY_Calibration` (research) | The platform shall show, for each part of the learning path, the confidence of the learner against the actual share of correct answers. | `REQ_STUDY_CompareInputs` | T |

Research sources: `SYS_STUDY_IdeaUnitRecall` §1 item 4 and §7.2; `SYS_STUDY_AnswerFeedback` §1 item 8 and §7.2; `SYS_STUDY_ConfidenceRating`, `SYS_STUDY_Pretest` and `SYS_STUDY_Calibration` §7.2.

## 7. Practice sections and item types

In a practice section the learner solves, builds, draws or performs with tools and gets feedback.
Each kind of practice is an item type, and each item type is a plugin.
The requirements state the plugin contracts. Each language, tool and domain grader is a plugin on a contract, so a new subject adds plugins and no requirement.

```mermaid
flowchart TB
    contract[Item-type plugin contract] --> auto[Graded by a plugin: numeric, symbolic, steps, code runner, tool check, audio grader]
    contract --> rubric[Graded by the learner with a rubric]
    auto --> grade[Grade, feedback and next item at once]
    rubric --> grade
    grade --> later[Optional agent grade, written later through the API]
```

### 7.1 Item-type contract

| Id | Requirement | Derives from | Verification |
|---|---|---|---|
| `SYS_STUDY_ItemTypePlugin` (gap study) | The platform shall accept item-type plugins, each with a body schema, an answer schema, an input schema, a view component and a grade function that runs on the computer of the learner. | `REQ_STUDY_PracticeSkills`, `REQ_STUDY_InputSections` | T |
| `SYS_STUDY_ItemTypeCatalog` (gap study) | The API shall return the installed item types, each with its schemas, so that the agent writes only valid learning items. | `REQ_STUDY_PracticeSkills`, `REQ_STUDY_AgentApi` | T |
| `SYS_STUDY_PartialScore` (gap study) | When a grade function returns a score between 0 and 1, the platform shall store the score and shall map it to the FSRS rating with the threshold of the item type. | `REQ_STUDY_PracticeSkills`, `REQ_STUDY_ValidatedTechniques` | T |
| `SYS_STUDY_GraderFeedback` (gap study) | When a grade function returns feedback, the web interface shall show the feedback with the correct answer and the source link. | `REQ_STUDY_PracticeSkills`, `REQ_STUDY_TraceToSource` | T |
| `SYS_STUDY_DeviceNeeds` (gap study) | The platform shall store for each item type the devices and the services that it needs, and shall put in a session only the items that the current device can run. | `REQ_STUDY_PracticeSkills`, `REQ_STUDY_ReadyAhead` | T |

### 7.2 Numeric, symbolic and structured practice

| Id | Requirement | Derives from | Verification |
|---|---|---|---|
| `SYS_STUDY_NumericAnswer` (gap study) | When the learner answers a numeric item, the platform shall accept the answer if its value is in the tolerance of the item after conversion to the unit of the item. | `REQ_STUDY_PracticeSkills` | T |
| `SYS_STUDY_SymbolicAnswer` (gap study) | When the learner answers a symbolic item, the platform shall accept the answer if a local algebra system finds it equivalent to the reference expression. | `REQ_STUDY_PracticeSkills` | T |
| `SYS_STUDY_ItemVariants` (gap study) | Where a learning item is a template with parameters, the platform shall make a new variant with new parameter values for each review and shall schedule the template with one FSRS state. | `REQ_STUDY_PracticeSkills`, `REQ_STUDY_ValidatedTechniques` | T |
| `SYS_STUDY_StepItems` (gap study) | The platform shall run learning items with ordered steps, shall grade each step, and shall store the score of each step with the input. | `REQ_STUDY_PracticeSkills`, `REQ_STUDY_StructuredInput` | T |
| `SYS_STUDY_FadedExamples` (gap study) | Where a learning item is a worked example with fading, when the learner solves a shown step correctly the configured number of times, the platform shall hide that step in the next review. | `REQ_STUDY_PracticeSkills` | T |
| `SYS_STUDY_ParsonsItem` (gap study) | The platform shall run Parsons items, in which the learner orders and indents given lines and leaves out distractor lines. | `REQ_STUDY_PracticeSkills` | T |
| `SYS_STUDY_ImageRegionItem` (gap study) | The platform shall run items in which the learner marks or labels regions of an image, and shall grade each mark against the reference regions. | `REQ_STUDY_PracticeSkills` | T |
| `SYS_STUDY_TimedDrill` (gap study) | The platform shall run drills of short classification items with a time limit, and shall store the response time of each answer. | `REQ_STUDY_PracticeSkills`, `REQ_STUDY_StructuredInput` | T |
| `SYS_STUDY_SkillInterleave` (gap study) | Where the learning path marks practice items as one skill group, the platform shall mix the items of the group in one session. | `REQ_STUDY_PracticeSkills`, `REQ_STUDY_ValidatedTechniques` | T |

### 7.3 Code runners, tools and audio graders

Each requirement in this table is a plugin contract.
A code runner is a plugin for one language. A tool is a plugin for one simulator or editor, for example a circuit simulator, a geometry tool or a game board. An audio grader is a plugin for one domain, for example the pronunciation of a language or the pitch and timing of a music performance.

| Id | Requirement | Derives from | Verification |
|---|---|---|---|
| `SYS_STUDY_CodeItem` (gap study) | The platform shall run code items through a code-runner plugin for the language of the item: the learner writes code in an editor with syntax highlight, and the runner runs the code against the tests of the item. | `REQ_STUDY_PracticeSkills` | T |
| `SYS_STUDY_CodeSandbox` (gap study) | The platform shall run learner code in a sandbox that blocks network access, limits run time and memory, and gives access only to the files of the item. | `REQ_STUDY_PracticeSkills`, `REQ_STUDY_LocalInstall` | T |
| `SYS_STUDY_TestFeedback` (gap study) | When a code item runs, the web interface shall show the result and the message of each visible test, and the count of passed hidden tests. | `REQ_STUDY_PracticeSkills` | T |
| `SYS_STUDY_ToolEmbed` (gap study) | The platform shall show tool plugins in a sandboxed frame inside a learning item, shall load the start state of the item into the tool, and shall read the final state of the tool as the input. | `REQ_STUDY_PracticeSkills`, `REQ_STUDY_StructuredInput` | T |
| `SYS_STUDY_StateCheck` (gap study) | When the learner submits a tool item, the platform shall grade the final state with the check function of the item. | `REQ_STUDY_PracticeSkills` | T |
| `SYS_STUDY_AudioGraderPlugin` (gap study) | Where an audio-grader plugin is installed for an item type, when the learner records an input of that type, the platform shall score the recording against the reference of the item on the computer of the learner and shall show each error with its time. | `REQ_STUDY_PracticeSkills`, `REQ_STUDY_InputSections` | T |

### 7.4 Rich input, rubrics and practice tasks

The learner grades open work with a rubric at once. The agent can add its own grade later, through the API.
The session continues with the self-grade, and the schedule uses the self-grade. See [decision 0010](../decisions/0010-optional-later-agent-grade.md).

| Id | Requirement | Derives from | Verification |
|---|---|---|---|
| `SYS_STUDY_FileInput` (gap study) | The web interface shall accept a photo, a drawing, a file, a video recording or a MIDI recording as the input of a learning item, and the platform shall store the file with the input record. | `REQ_STUDY_PracticeSkills`, `REQ_STUDY_StructuredInput` | T |
| `SYS_STUDY_MediaCompare` (gap study) | The web interface shall show a media input next to the reference of its item or next to an earlier attempt. | `REQ_STUDY_PracticeSkills`, `REQ_STUDY_CompareInputs` | T |
| `SYS_STUDY_Rubric` (gap study) | Where a learning item has a rubric, the platform shall ask the learner for a level on each criterion and shall compute the self-grade from the weights of the criteria. | `REQ_STUDY_PracticeSkills`, `REQ_STUDY_InputSections` | T |
| `SYS_STUDY_SelfGradeAtOnce` (gap study) | When the learner submits a self-grade, the platform shall store it, update the schedule from it and show the next item at once, while the agent is connected or disconnected. | `REQ_STUDY_PracticeSkills`, `REQ_STUDY_ReadyAhead` | T |
| `SYS_STUDY_AgentGrade` (gap study) | When the agent writes a grade for an input through the API, the platform shall store it as an agent grade with its level per criterion and its comment, apart from the self-grade, and shall show both to the learner. | `REQ_STUDY_PracticeSkills`, `REQ_STUDY_AgentApi`, `REQ_STUDY_CompareInputs` | T |
| `SYS_STUDY_ReviewQueue` (gap study) | The API shall return the inputs with a rubric that have a self-grade and no agent grade. | `REQ_STUDY_PracticeSkills`, `REQ_STUDY_AgentApi` | T |
| `SYS_STUDY_PracticeTask` (gap study) | The platform shall run practice tasks, each with its instructions, its named metrics with units and its target values, and shall store the values that the learner records in each session. | `REQ_STUDY_PracticeSkills`, `REQ_STUDY_StructuredInput` | T |
| `SYS_STUDY_MetricSeries` (gap study) | The platform shall show each metric of a practice task as a time series against its target. | `REQ_STUDY_PracticeSkills`, `REQ_STUDY_ProgressViews` | T |

### 7.5 Plugin kit

An agent builds a new learning tool as a plugin, for example a circuit board for electronics or an interpreter for a programming language.
The plugin kit gives the agent what it needs to build the plugin and to prove that it works before the learner uses it.

| Id | Requirement | Derives from | Verification |
|---|---|---|---|
| `SYS_STUDY_PluginKit` (plugin kit) | The repository shall contain a plugin kit for each plugin kind: a template, the contract documentation and an offline test tool that checks a plugin against its contract and reports each failure. | `REQ_STUDY_PracticeSkills`, `REQ_STUDY_AgentApi` | I, T |
| `SYS_STUDY_PluginInstall` (plugin kit) | When the agent installs a plugin through the API, the platform shall validate the plugin against its contract, shall reject it with each error if it fails, and shall enable it only for the learning path that the agent names. | `REQ_STUDY_PracticeSkills`, `REQ_STUDY_AgentApi` | T |

## 8. Progress and time

| Id | Requirement | Derives from | Verification |
|---|---|---|---|
| `SYS_STUDY_ProgressSeries` | The platform shall show, for each part of the learning path, the score of the test answers per week as a time series. | `REQ_STUDY_ProgressViews` | T |
| `SYS_STUDY_ProgressFromRecords` | The platform shall compute each shown progress value from the stored inputs. | `REQ_STUDY_ProgressViews`, `REQ_STUDY_LearnerRecord` | I, T |
| `SYS_STUDY_PredictedRetention` (research) | The platform shall show, for each part of the learning path, the predicted retention today and, where the path has a deadline, at the deadline, from the FSRS state of its learning items. | `REQ_STUDY_ProgressViews`, `REQ_STUDY_DeadlineWarning` | T |
| `SYS_STUDY_TimeTarget` | The platform shall store the time target of each learning path in minutes per weekday, with the date from which it is valid. | `REQ_STUDY_TimeTarget` | T |
| `SYS_STUDY_ActiveTime` | The platform shall measure the active study time from signals that the web interface sends while the page is visible, and shall stop the count after the configured idle time. | `REQ_STUDY_TimeTarget` | T |
| `SYS_STUDY_TimeDetails` | When the learner opens the time details, the web interface shall show the time target and the actual study time per day for the chosen period. | `REQ_STUDY_TimeTarget` | T |
| `SYS_STUDY_TaskEstimates` | The platform shall estimate the minutes of each planned task from the measured times of the learner, with configured default values before there is data. | `REQ_STUDY_AdaptRoadmap` | T |
| `SYS_STUDY_RoadmapFit` | When the mean actual study time of the last 14 days is less than the time target, the platform shall build the roadmap of the next days to fit that mean time. | `REQ_STUDY_AdaptRoadmap` | T |
| `SYS_STUDY_RetentionFromBudget` (research) | The platform shall set the desired retention of a path to the highest value whose simulated review minutes fit in the available study time, and shall show the extra minutes per day of a higher value. | `REQ_STUDY_AdaptRoadmap`, `REQ_STUDY_TimeTarget` | T |
| `SYS_STUDY_NewContentFromCapacity` (research) | The platform shall set the number of new learning items per day so that the simulated review minutes stay in the available study time. | `REQ_STUDY_AdaptRoadmap` | T |
| `SYS_STUDY_BacklogOrder` (research) | When the due reviews need more minutes than the day has, the platform shall order them from the lowest predicted retention to the highest. | `REQ_STUDY_AdaptRoadmap` | T |
| `SYS_STUDY_LoadBalance` (research) | The platform shall put each review on the day, in the FSRS fuzz range, that has the lowest planned minutes relative to the time of that day. | `REQ_STUDY_AdaptRoadmap` | T |
| `SYS_STUDY_DeadlineNeed` | Where a learning path has a deadline, the platform shall compute the daily minutes needed to finish the path before the deadline, from the remaining learning items and the task estimates. | `REQ_STUDY_DeadlineWarning` | T |
| `SYS_STUDY_DeadlineAlert` | Where a learning path has a deadline, when the actual study time is less than the daily minutes needed, the web interface shall show a warning on the roadmap with the daily minutes needed. | `REQ_STUDY_DeadlineWarning` | T |
| `SYS_STUDY_RoadmapView` (concept) | The web interface shall show the roadmap of the next days, each day with its planned tasks, its units and its planned minutes. | `REQ_STUDY_AdaptRoadmap`, `REQ_STUDY_ProgressViews` | T |

Research sources: `SYS_STUDY_PredictedRetention` §1 item 9 and §7.2; `SYS_STUDY_RetentionFromBudget` §1 item 10 and §4.3; `SYS_STUDY_NewContentFromCapacity` §1 item 11 and §4.3; `SYS_STUDY_BacklogOrder` §4.3 and §7.3; `SYS_STUDY_LoadBalance` §4.3 and §7.2.

## 9. Records for the agent

| Id | Requirement | Derives from | Verification |
|---|---|---|---|
| `SYS_STUDY_SubjectRecordApi` | The API shall return the record of a subject: its sources with their origins, its units and its learning paths. | `REQ_STUDY_LearnerRecord`, `REQ_STUDY_AgentApi` | T |
| `SYS_STUDY_LearnerRecordApi` | The API shall return the record of the learner for a learning path: the goal, the inputs with their grades, the progress values, the review states and the study time. | `REQ_STUDY_LearnerRecord`, `REQ_STUDY_AgentApi` | T |
| `SYS_STUDY_AgentItems` | When the agent adds learning items through the API, the platform shall link each item to its unit and shall include the items in the next prepared session. | `REQ_STUDY_LearnerRecord`, `REQ_STUDY_AgentApi`, `REQ_STUDY_ReadyAhead` | T |
| `SYS_STUDY_RecordsSince` (concept) | The API shall return the inputs, the flags and the path changes of a learning path since a given date and time. | `REQ_STUDY_LearnerRecord`, `REQ_STUDY_AgentApi` | T |

## 10. Coverage of stakeholder requirements

| Stakeholder requirement | System requirements |
|---|---|
| `REQ_STUDY_LocalInstall` | `SYS_STUDY_InstallFromRepo`, `SYS_STUDY_SingleCommandStart`, `SYS_STUDY_LocalData`, `SYS_STUDY_CodeSandbox` |
| `REQ_STUDY_PhoneAccess` | `SYS_STUDY_LoopbackServer`, `SYS_STUDY_PrivateNetworkAccess`, `SYS_STUDY_PhoneLayout`, `SYS_STUDY_WideBlocks` |
| `REQ_STUDY_AgentApi` | `SYS_STUDY_ApiOperations`, `SYS_STUDY_ApiDescription`, `SYS_STUDY_ApiValidation`, `SYS_STUDY_AgentGuide`, `SYS_STUDY_CorpusOutline`, `SYS_STUDY_UnitRead`, `SYS_STUDY_CorpusSearch`, `SYS_STUDY_UnitCard`, `SYS_STUDY_RelatedUnits`, `SYS_STUDY_VerifyCitation`, `SYS_STUDY_SearchResultSize`, `SYS_STUDY_IngestReport`, `SYS_STUDY_StructureEdit`, `SYS_STUDY_ItemCitationCheck`, `SYS_STUDY_NarrationText`, `SYS_STUDY_ItemTypeCatalog`, `SYS_STUDY_AgentGrade`, `SYS_STUDY_ReviewQueue`, `SYS_STUDY_SubjectRecordApi`, `SYS_STUDY_LearnerRecordApi`, `SYS_STUDY_AgentItems`, `SYS_STUDY_RecordsSince`, `SYS_STUDY_PluginKit`, `SYS_STUDY_PluginInstall` |
| `REQ_STUDY_CollectCorpus` | `SYS_STUDY_SourceDownload`, `SYS_STUDY_RawCorpus`, `SYS_STUDY_SourceFormats` |
| `REQ_STUDY_SourceOrigin` | `SYS_STUDY_OriginRecord`, `SYS_STUDY_CorpusView`, `SYS_STUDY_SourceLinkView` |
| `REQ_STUDY_StructureCorpus` | `SYS_STUDY_TextExtraction`, `SYS_STUDY_UnitSplit`, `SYS_STUDY_CorpusOutline`, `SYS_STUDY_UnitRead`, `SYS_STUDY_CorpusSearch`, `SYS_STUDY_UnitCard`, `SYS_STUDY_RelatedUnits`, `SYS_STUDY_SearchResultSize`, `SYS_STUDY_FormulaExtraction`, `SYS_STUDY_UnitFigures`, `SYS_STUDY_SourceFormats`, `SYS_STUDY_IngestReport`, `SYS_STUDY_StructureEdit`, `SYS_STUDY_CorpusView`, `SYS_STUDY_RichText` |
| `REQ_STUDY_TraceToSource` | `SYS_STUDY_UnitRead`, `SYS_STUDY_VerifyCitation`, `SYS_STUDY_ItemSourceLink`, `SYS_STUDY_SourceLinkView`, `SYS_STUDY_ItemCitationCheck`, `SYS_STUDY_NarrationPlayback`, `SYS_STUDY_AnswerFeedback`, `SYS_STUDY_GraderFeedback` |
| `REQ_STUDY_PathFormat` | `SYS_STUDY_PathSchema`, `SYS_STUDY_PathAccept`, `SYS_STUDY_PathErrors`, `SYS_STUDY_PathUpdate` |
| `REQ_STUDY_GoalShapedPath` | `SYS_STUDY_PathGoal`, `SYS_STUDY_PathUnits`, `SYS_STUDY_PathChoice`, `SYS_STUDY_PathSettingsView` |
| `REQ_STUDY_ValidatedTechniques` | `SYS_STUDY_ItemFsrs`, `SYS_STUDY_RecallFirst`, `SYS_STUDY_DesiredRetention`, `SYS_STUDY_SubjectParameters`, `SYS_STUDY_GradedRating`, `SYS_STUDY_RelearningCriterion`, `SYS_STUDY_UnitMemoryModel`, `SYS_STUDY_DeadlineCap`, `SYS_STUDY_ConfusableInterleave`, `SYS_STUDY_CardSection`, `SYS_STUDY_IdeaUnitRecall`, `SYS_STUDY_PartialScore`, `SYS_STUDY_ItemVariants`, `SYS_STUDY_SkillInterleave` |
| `REQ_STUDY_StudySections` | `SYS_STUDY_PhoneLayout`, `SYS_STUDY_ConfusableInterleave`, `SYS_STUDY_ReadSection`, `SYS_STUDY_RichText`, `SYS_STUDY_WideBlocks`, `SYS_STUDY_ItemMedia`, `SYS_STUDY_MediaSection`, `SYS_STUDY_NarrationText`, `SYS_STUDY_LocalSpeech`, `SYS_STUDY_NarrationPlayback`, `SYS_STUDY_VoiceSettings`, `SYS_STUDY_CardSection` |
| `REQ_STUDY_InputSections` | `SYS_STUDY_AudioRecall`, `SYS_STUDY_IdeaUnitRecall`, `SYS_STUDY_WrittenInput`, `SYS_STUDY_ExercisesAndTests`, `SYS_STUDY_AnswerFeedback`, `SYS_STUDY_ConfidenceRating`, `SYS_STUDY_Pretest`, `SYS_STUDY_ItemTypePlugin`, `SYS_STUDY_AudioGraderPlugin`, `SYS_STUDY_Rubric` |
| `REQ_STUDY_PracticeSkills` | `SYS_STUDY_ItemMedia`, `SYS_STUDY_ItemTypePlugin`, `SYS_STUDY_ItemTypeCatalog`, `SYS_STUDY_PartialScore`, `SYS_STUDY_GraderFeedback`, `SYS_STUDY_DeviceNeeds`, `SYS_STUDY_NumericAnswer`, `SYS_STUDY_SymbolicAnswer`, `SYS_STUDY_ItemVariants`, `SYS_STUDY_StepItems`, `SYS_STUDY_FadedExamples`, `SYS_STUDY_ParsonsItem`, `SYS_STUDY_ImageRegionItem`, `SYS_STUDY_TimedDrill`, `SYS_STUDY_SkillInterleave`, `SYS_STUDY_CodeItem`, `SYS_STUDY_CodeSandbox`, `SYS_STUDY_TestFeedback`, `SYS_STUDY_ToolEmbed`, `SYS_STUDY_StateCheck`, `SYS_STUDY_AudioGraderPlugin`, `SYS_STUDY_FileInput`, `SYS_STUDY_MediaCompare`, `SYS_STUDY_Rubric`, `SYS_STUDY_SelfGradeAtOnce`, `SYS_STUDY_AgentGrade`, `SYS_STUDY_ReviewQueue`, `SYS_STUDY_PracticeTask`, `SYS_STUDY_MetricSeries`, `SYS_STUDY_PluginKit`, `SYS_STUDY_PluginInstall` |
| `REQ_STUDY_StructuredInput` | `SYS_STUDY_InputRecord`, `SYS_STUDY_ItemFlag`, `SYS_STUDY_StepItems`, `SYS_STUDY_TimedDrill`, `SYS_STUDY_ToolEmbed`, `SYS_STUDY_FileInput`, `SYS_STUDY_PracticeTask` |
| `REQ_STUDY_CompareInputs` | `SYS_STUDY_ConfidenceRating`, `SYS_STUDY_InputHistory`, `SYS_STUDY_WeakPoints`, `SYS_STUDY_Calibration`, `SYS_STUDY_MediaCompare`, `SYS_STUDY_AgentGrade` |
| `REQ_STUDY_ReadyAhead` | `SYS_STUDY_NarrationText`, `SYS_STUDY_SpeechAhead`, `SYS_STUDY_SessionPrebuild`, `SYS_STUDY_SessionStart`, `SYS_STUDY_StudyOffline`, `SYS_STUDY_DeviceNeeds`, `SYS_STUDY_SelfGradeAtOnce`, `SYS_STUDY_AgentItems` |
| `REQ_STUDY_ProgressViews` | `SYS_STUDY_MetricSeries`, `SYS_STUDY_ProgressSeries`, `SYS_STUDY_ProgressFromRecords`, `SYS_STUDY_PredictedRetention`, `SYS_STUDY_RoadmapView` |
| `REQ_STUDY_TimeTarget` | `SYS_STUDY_PathSettingsView`, `SYS_STUDY_TimeTarget`, `SYS_STUDY_ActiveTime`, `SYS_STUDY_TimeDetails`, `SYS_STUDY_RetentionFromBudget` |
| `REQ_STUDY_AdaptRoadmap` | `SYS_STUDY_TaskEstimates`, `SYS_STUDY_RoadmapFit`, `SYS_STUDY_RetentionFromBudget`, `SYS_STUDY_NewContentFromCapacity`, `SYS_STUDY_BacklogOrder`, `SYS_STUDY_LoadBalance`, `SYS_STUDY_RoadmapView` |
| `REQ_STUDY_DeadlineWarning` | `SYS_STUDY_PathGoal`, `SYS_STUDY_DeadlineCap`, `SYS_STUDY_PredictedRetention`, `SYS_STUDY_DeadlineNeed`, `SYS_STUDY_DeadlineAlert` |
| `REQ_STUDY_LearnerRecord` | `SYS_STUDY_LocalData`, `SYS_STUDY_PathUpdate`, `SYS_STUDY_ItemFlag`, `SYS_STUDY_ProgressFromRecords`, `SYS_STUDY_SubjectRecordApi`, `SYS_STUDY_LearnerRecordApi`, `SYS_STUDY_AgentItems`, `SYS_STUDY_RecordsSince` |
