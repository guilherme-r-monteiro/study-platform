# Web interface

The web interface has the sections of the [concept of operations](../concept/concept-of-operations.md#2-section-map).
It runs in the browser of the computer and of the phone, with one layout that fits 360 CSS pixels.

Satisfies: `SYS_STUDY_PhoneLayout`, `SYS_STUDY_WideBlocks`, `SYS_STUDY_RichText`, `SYS_STUDY_ItemMedia`, `SYS_STUDY_ReadSection`, `SYS_STUDY_MediaSection`, `SYS_STUDY_NarrationPlayback`, `SYS_STUDY_CardSection`, `SYS_STUDY_RecallFirst`, `SYS_STUDY_SessionStart`, `SYS_STUDY_AudioRecall`, `SYS_STUDY_IdeaUnitRecall`, `SYS_STUDY_WrittenInput`, `SYS_STUDY_AnswerFeedback`, `SYS_STUDY_ConfidenceRating`, `SYS_STUDY_InputHistory`, `SYS_STUDY_FileInput`, `SYS_STUDY_MediaCompare`, `SYS_STUDY_Rubric`, `SYS_STUDY_ToolEmbed`, `SYS_STUDY_TestFeedback`, `SYS_STUDY_ItemFlag`, `SYS_STUDY_CorpusView`, `SYS_STUDY_SourceLinkView`, `SYS_STUDY_PathSettingsView`, `SYS_STUDY_PathChoice`, `SYS_STUDY_RoadmapView`, `SYS_STUDY_TimeDetails`, `SYS_STUDY_DeadlineAlert`, `SYS_STUDY_ProgressSeries`, `SYS_STUDY_Calibration`, `SYS_STUDY_WeakPoints`, `SYS_STUDY_MetricSeries`, `SYS_STUDY_AudioGraderPlugin`.
Components: `CMP_WebShell`, `CMP_RenderPipeline`, `CMP_FrameHost`, `CMP_StudyViews`, `CMP_InputViews`, `CMP_TrackingViews`, `CMP_SetupViews`.
Decision: [0019](../decisions/0019-web-stack.md).

## 1. Structure

```mermaid
flowchart TB
    shell[Web shell: navigation, active path, device kind, heartbeat] --> today[Today]
    shell --> studyv[Study views: Read, Listen, Watch, Review cards]
    shell --> inputv[Input views: Record recall, Write, Debate, Exercises, Tests, Practice]
    shell --> trackv[Tracking views: Progress, Plan, History]
    shell --> setupv[Setup views: Corpus, Path setup]
    studyv --> render[Render pipeline: Markdown, math, code, tables, media]
    inputv --> render
    inputv --> frames[Frame host: item views, tools, code runners, renderer plugins]
    render --> frames
```

The interface is a set of JavaScript modules served by the platform server, without a build step.
The screen design step (slice 0) gives the mockups and the design system; slice 1 builds the app shell from them, with an empty page for each section.
Each section calls the [API](agent-api.md). No section holds a rule of the engine: grades, schedules and plans come from the server.

## 2. Sections

| Section | View | What it shows and takes | Requirements |
|---|---|---|---|
| Today | `today` | The prepared session of the device; the first item in 2 s or less; then items one at a time | `SYS_STUDY_SessionStart` |
| Read | `read` | The text of a unit, rendered; passages with their locators; figures; a link to open the source at the page | `SYS_STUDY_ReadSection`, `SYS_STUDY_RichText` |
| Listen | `listen` | The narration audio with speed control, the narration text and the source link | `SYS_STUDY_NarrationPlayback` |
| Watch | `watch` | The audio or video span of a unit, from its start to its end time, with speed control and the last position | `SYS_STUDY_MediaSection` |
| Review cards | `review` | Due cards one at a time: prompt, recall, then answer and rating | `SYS_STUDY_CardSection`, `SYS_STUDY_RecallFirst` |
| Record recall | `recall` | Recorder for a spoken recall, or a text box; then the idea units of the unit to mark | `SYS_STUDY_AudioRecall`, `SYS_STUDY_IdeaUnitRecall` |
| Write, Debate | `write` | Text box for a summary or a free debate, linked to the unit | `SYS_STUDY_WrittenInput` |
| Exercises, Tests | `item` | The item view of its type in a frame; confidence for test items; feedback with the correct answer and the source link | `SYS_STUDY_ExercisesAndTests`, `SYS_STUDY_ConfidenceRating`, `SYS_STUDY_AnswerFeedback` |
| Practice | `item` | Code editor and test results, embedded tools, file inputs, rubric, practice metrics, audio grader errors on the recording | `SYS_STUDY_ToolEmbed`, `SYS_STUDY_TestFeedback`, `SYS_STUDY_FileInput`, `SYS_STUDY_Rubric`, `SYS_STUDY_PracticeTask`, `SYS_STUDY_AudioGraderPlugin` |
| Progress | `progress` | Score per week per part, predicted retention, calibration, weak points, metric series | `SYS_STUDY_ProgressSeries`, `SYS_STUDY_PredictedRetention`, `SYS_STUDY_Calibration`, `SYS_STUDY_WeakPoints`, `SYS_STUDY_MetricSeries` |
| History | `history` | Inputs of an item or a unit in time order; two attempts side by side; media inputs next to the reference; self-grade next to the agent grade | `SYS_STUDY_InputHistory`, `SYS_STUDY_MediaCompare`, `SYS_STUDY_AgentGrade` |
| Plan | `plan` | Roadmap of the next 14 days; time details; the deadline warning | `SYS_STUDY_RoadmapView`, `SYS_STUDY_TimeDetails`, `SYS_STUDY_DeadlineAlert` |
| Corpus | `corpus` | Sources with their origins and unit trees | `SYS_STUDY_CorpusView` |
| Source link | `source` | The text of the unit of an item and the origin of its source | `SYS_STUDY_SourceLinkView` |
| Path setup | `paths` | Paths with goals and units; the active path; deadline, time target and voice settings | `SYS_STUDY_PathSettingsView`, `SYS_STUDY_PathChoice`, `SYS_STUDY_VoiceSettings` |

Each item view has a "flag" control: a reason, then the item leaves the scores and the sessions (`SYS_STUDY_ItemFlag`).

## 3. Rendering

| Content | How |
|---|---|
| Markdown | markdown-it, with raw HTML off |
| Math | KaTeX, offline |
| Code | Syntax highlight (highlight.js) |
| Tables | Markdown tables |
| Other fenced blocks | The renderer plugin of the fence language, in a frame; a block without a renderer shows as code (`SYS_STUDY_RichText`) |
| Media in items | Images, image regions, audio ranges, video ranges and 3D models (`model-viewer`) from the corpus files (`SYS_STUDY_ItemMedia`) |

All libraries are files in the repository, so the interface needs no network beyond the platform server.
Text from the agent is rendered with raw HTML off, so an item cannot run a script in the page.

## 4. Phone layout

| Rule | Detail | Requirement |
|---|---|---|
| Width | Each page fits 360 CSS pixels; one column below 600 pixels | `SYS_STUDY_PhoneLayout` |
| Wide blocks | Tables, code, formulas and frames wider than the screen scroll sideways in their own box; the page does not | `SYS_STUDY_WideBlocks` |
| Touch | Targets of at least 44 pixels | `SYS_STUDY_PhoneLayout` |
| Recorder | The `MediaRecorder` API on the computer and on the phone; the file uploads after the recording ends | `SYS_STUDY_AudioRecall`, `SYS_STUDY_FileInput` |
| Camera | A file input with `capture` for photos of paper work | `SYS_STUDY_FileInput` |
| Device kind | The shell sends `phone` or `computer` from the screen width and input type, so Today gets the right prepared session | `SYS_STUDY_DeviceNeeds` |

## 5. Fast start

The first item shows in 2 s or less (`SYS_STUDY_SessionStart`):

1. The session is built before (`SYS_STUDY_SessionPrebuild`). `get_today` reads one stored row and returns the first item and the list of the next items.
2. The response is compressed. The first item needs only its body, its view assets and its media link.
3. The frame of the first item loads at once. The frames and media of the next items load while the learner works on the current item.
4. A test measures the time from the request to the `ready` message of the first frame, with a throttled phone profile in a headless browser.

## 6. Reuse from the existing installation

The current interface (`pscpp/web/static/app.js`, `app.css`) has the reader, the recorder, the playback bar with speed and position, the review cards and the planning view.
These parts move into the new modules section by section. The current interface stays in use until each section is in the new interface ([migration.md](migration.md)).
