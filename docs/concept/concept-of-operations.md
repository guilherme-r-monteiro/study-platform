# Concept of operations

Status: proposal for review. Date: 2026-12-06.

This document tells how the learner uses the platform, alone and with an agent.
It sits between the [stakeholder requirements](../requirements/stakeholder-requirements.md) and the [system requirements](../requirements/system-requirements.md).
It names no technique and no screen design. The architecture comes after approval.
The terms source, corpus, unit, leaf unit, passage, unit card, learning item, item type, rubric, self-grade, agent grade, learning path and input have the meaning in the [glossary](../requirements/system-requirements.md#glossary).
The examples use Spanish as the subject. Journey J9 uses a programming subject.

```mermaid
flowchart TB
    stk[Stakeholder requirements: what the learner needs] --> conops[Concept of operations: how the learner uses the platform]
    conops --> sys[System requirements: what the platform shall do]
    sys --> arch[Architecture: how the platform does it]
```

## 1. Two modes of use

```mermaid
flowchart TB
    subgraph agentmode[Learner with an agent: from a computer, through the API]
        collect[Collect the corpus] --> setup[Set up the learning path]
        setup --> create[Create material: unit cards, items, narration]
        create --> consult[Consult the subject and the learner records]
        consult --> grade[Grade open work later, optional]
    end
    subgraph alone[Learner alone: from a computer or a phone, through the web interface]
        study[Study: read, listen, watch, review cards] --> input[Give input: recall, write, debate, exercises, tests]
        input --> practice[Practice: solve, build, draw, perform with tools]
        practice --> progress[See progress, plan and time]
    end
    consult --> study
    progress --> consult
```

**Learner alone.** The learner opens the web interface on a computer or on a phone.
The platform runs every study and input section without the agent (`SYS_STUDY_StudyOffline`).
The sessions are ready before the learner opens them (`SYS_STUDY_SessionPrebuild`).
The platform schedules, records and adapts with fixed rules. No language model runs in a study session.
The learner grades open work with a rubric at once. The agent can add its own grade later ([decision 0010](../decisions/0010-optional-later-agent-grade.md)).

**Learner with an agent.** The learner talks to an AI agent of any vendor, on the computer.
The agent uses the HTTP API (`SYS_STUDY_ApiOperations`) and the agent guide (`SYS_STUDY_AgentGuide`).
The agent collects the corpus, proposes the learning path, writes the material and reads the records.
The learner decides the goal, the deadline and the time target, and accepts the path.

| Capability | Learner alone | Learner with an agent |
|---|---|---|
| Install and start the platform | Yes | No |
| Open the platform on a phone | Yes | No |
| Download or import sources into the corpus | No | Yes |
| Structure the corpus into units and correct the structure | No | Yes |
| Look at the corpus, its sources and its units | Yes | Yes |
| Write unit cards with citations | No | Yes |
| Define the goal, the deadline and the time target | Yes | Yes |
| Write and update the learning path | No | Yes |
| Choose the active learning path | Yes | No |
| Write learning items and narration texts | No | Yes |
| Read, listen, watch and review cards | Yes | No |
| Record recall, write, debate, do exercises and tests | Yes | No |
| Practice with tools: code, tool items, file inputs, practice tasks | Yes | No |
| Grade open work with a rubric | Yes (self-grade, at once) | Yes (agent grade, later, optional) |
| See the history of inputs and the weak points | Yes | Yes (through the records) |
| See progress, plan and time | Yes | Yes (through the records) |
| Adapt the roadmap to the actual study time | Platform, without either | Platform, without either |
| Read the subject and the learner records | No | Yes |
| Flag a wrong learning item | Yes | No (reads the flags) |

## 2. Section map

```mermaid
flowchart TB
    today[Today: the next session and its tasks] --> studyg[Study sections]
    studyg --> read[Read]
    studyg --> listen[Listen]
    studyg --> watch[Watch]
    studyg --> cards[Review cards]
    cards --> inputg[Input sections]
    inputg --> recall[Record recall]
    inputg --> write[Write]
    inputg --> debate[Debate]
    inputg --> exercises[Exercises]
    inputg --> tests[Tests]
    tests --> practiceg[Practice sections]
    practiceg --> trackg[Tracking sections]
    trackg --> progress[Progress]
    trackg --> plan[Plan]
    plan --> setupg[Setup sections]
    setupg --> corpus[Corpus]
    setupg --> pathsetup[Path setup]
```

| Section | Purpose | What the learner does there | Main requirements |
|---|---|---|---|
| Today | Start the next prepared session at once | Opens the session and goes through its tasks in order | `SYS_STUDY_SessionPrebuild`, `SYS_STUDY_SessionStart` |
| Read | Show the text of a unit | Reads the unit; opens a passage at its source location | `SYS_STUDY_ReadSection`, `SYS_STUDY_SourceLinkView` |
| Listen | Play the narration of an item or a unit | Listens on the phone, with speed control and the narration text | `SYS_STUDY_NarrationPlayback`, `SYS_STUDY_LocalSpeech`, `SYS_STUDY_VoiceSettings` |
| Watch | Play the audio or video span of a unit | Watches the span, continues from the last position | `SYS_STUDY_MediaSection` |
| Review cards | Spaced review of due cards | Recalls the answer, then sees it and rates it | `SYS_STUDY_CardSection`, `SYS_STUDY_RecallFirst`, `SYS_STUDY_ItemFsrs` |
| Record recall | Free recall of a due unit | Speaks what is remembered, then marks the idea units recalled | `SYS_STUDY_AudioRecall`, `SYS_STUDY_IdeaUnitRecall`, `SYS_STUDY_UnitMemoryModel` |
| Write | Written summary of a unit | Writes a summary from memory | `SYS_STUDY_WrittenInput` |
| Debate | Free text about a unit | Writes an argument, an opinion or a question about the unit | `SYS_STUDY_WrittenInput` |
| Exercises | Practice on the items of a unit | Answers, sees the correct answer and its source | `SYS_STUDY_ExercisesAndTests`, `SYS_STUDY_AnswerFeedback` |
| Tests | Graded test over a part of the path | Answers with a confidence rating, then sees the feedback | `SYS_STUDY_ExercisesAndTests`, `SYS_STUDY_ConfidenceRating`, `SYS_STUDY_Pretest` |
| Practice | Solve, build, draw or perform with tools and get feedback | Writes code, uses an embedded tool, adds a photo or a recording, rates a rubric, records practice metrics | `SYS_STUDY_ItemTypePlugin`, `SYS_STUDY_CodeItem`, `SYS_STUDY_ToolEmbed`, `SYS_STUDY_FileInput`, `SYS_STUDY_Rubric`, `SYS_STUDY_PracticeTask` |
| Progress | Show the change over time | Looks at the score per week, the predicted retention, the calibration, the history and the weak points | `SYS_STUDY_ProgressSeries`, `SYS_STUDY_PredictedRetention`, `SYS_STUDY_Calibration`, `SYS_STUDY_InputHistory`, `SYS_STUDY_WeakPoints` |
| Plan | Show the roadmap and the time | Looks at the next days, the time target against the actual time, and the deadline warning | `SYS_STUDY_RoadmapView`, `SYS_STUDY_RoadmapFit`, `SYS_STUDY_TimeDetails`, `SYS_STUDY_DeadlineAlert` |
| Corpus | Show the sources and their units | Looks at each source, its origin and its unit tree | `SYS_STUDY_CorpusView`, `SYS_STUDY_OriginRecord`, `SYS_STUDY_CorpusOutline` |
| Path setup | Show the paths and their settings | Chooses the active path; sets the goal, the deadline, the time target and the voice | `SYS_STUDY_PathSettingsView`, `SYS_STUDY_PathChoice`, `SYS_STUDY_PathGoal`, `SYS_STUDY_TimeTarget`, `SYS_STUDY_VoiceSettings` |

The web views of the Plan, Corpus and Path setup sections come from the accepted gaps G6, G8 and G4 (§5.2).

## 3. Unit model in use

The corpus study defines how a source becomes units.
The leaf unit is the unit of study: a path lists it, a review cycle schedules it, a recall scores it. The glossary defines it.
The passage is the unit of citation: each unit card and each learning item cites passages.

```mermaid
flowchart TB
    corpus[Corpus: all sources of one subject] --> source[Source: one file, never changed]
    source --> layer[Text layer: text with page markers, or transcript with times]
    layer --> tree[Unit tree: chapters, then sections]
    tree --> leaf[Leaf unit: 5 to 30 minutes; the unit of study]
    leaf --> passage[Passage: one paragraph or 30 to 60 s of speech; the unit of citation]
    leaf --> card[Unit card: summary, key terms, prerequisites, citations]
    passage --> item[Learning item: cites passages with a quote]
```

The platform finds the structure in this order: embedded structure (PDF outline, chapter markers), then headings, then topic cuts, then fixed page or time ranges.
The agent and the learner can correct the tree. A manual correction wins over a detected structure.

## 4. Journeys

Each journey has a vertical diagram and numbered steps.
A step id is the journey number and the step number, for example J1.3.
The trace in §5 uses these ids.

### J1. Set up a new learning path with an agent

The learner wants to speak Spanish on a trip in 4 months, 30 minutes per day.

```mermaid
flowchart TB
    s1[1 Learner tells the agent the goal, deadline and time target] --> s2[2 Agent adds sources from URLs and files]
    s2 --> s3[3 Platform keeps each file and records its origin]
    s3 --> s4[4 Platform extracts the text and builds the unit tree]
    s4 --> s5[5 Agent reads the ingestion report and corrects the structure]
    s5 --> s6[6 Agent reads the outline and the candidate units]
    s6 --> s7[7 Agent writes unit cards with citations]
    s7 --> s8[8 Agent finds overlaps between sources]
    s8 --> s9[9 Agent writes the learning path]
    s9 --> s10[10 Agent writes the items and narration of the first units]
    s10 --> s11[11 Platform checks each citation]
    s11 --> s12[12 Platform prepares the first session]
    s12 --> s13[13 Learner sees the path, the corpus and starts the session]
```

1. The learner tells the agent the goal, the deadline and the time target.
2. The agent adds a grammar book, a PDF, an audiobook and a video, from URLs and local files.
3. The platform keeps each file unchanged and records its title, type, origin, date and hash.
4. The platform extracts the text, or a transcript with times, and builds the unit tree of each source.
5. The agent reads the ingestion report (structure origin, unit count, sizes, warnings) and splits, merges or renames units where the detection failed.
6. The agent reads the outline of the subject and the full text of the candidate units for the goal.
7. The agent writes a unit card for each candidate unit. Each statement cites passages.
8. The agent asks for the related units of other sources, to find overlaps.
9. The agent writes the learning path: the goal, the deadline, the time target and the ordered units. The learner accepts it.
10. The agent writes the cards, questions, exercises and narration texts of the first units. Each item cites passages with a quote.
11. The platform checks each citation and rejects the items whose quote is not in the passage.
12. The platform generates the speech and builds the sessions of the next day.
13. The learner opens the Path setup and Corpus sections, sees the path and the sources, and starts the first session.

### J2. A daily study session on the phone

The agent is not connected. The computer is on.

```mermaid
flowchart TB
    s1[1 Learner opens the platform on the phone through the VPN] --> s2[2 Today shows the prepared session at once]
    s2 --> s3[3 Due cards: recall, then answer, then rate]
    s3 --> s4[4 Wrong cards come back in the same session]
    s4 --> s5[5 Pretest on the new unit]
    s5 --> s6[6 Listen to the narration or read the new unit]
    s6 --> s7[7 Exercises with feedback and source link]
    s7 --> s8[8 Platform counts the active time]
    s8 --> s9[9 Platform reschedules and stores each input]
```

1. The learner opens the platform on the phone through the private network.
2. The Today section shows the first item of the prepared session in 2 seconds or less.
3. The learner reviews the due cards: recalls the answer, sees it, and rates it.
4. A card with a wrong answer comes back later in the same session until the learner recalls it.
5. The platform offers a pretest on the items of the new unit.
6. The learner listens to the narration of the new unit, or reads its text.
7. The learner does the exercises of the unit and sees the correct answer and its source link after each answer.
8. The platform counts the active time while the page is visible.
9. The platform stores each input and updates the review schedule of each item.

### J3. Recorded and written active recall, compared over time

```mermaid
flowchart TB
    s1[1 Unit is due for recall] --> s2[2 Learner records a spoken recall without the text]
    s2 --> s3[3 Platform transcribes it on the computer]
    s3 --> s4[4 Learner marks the idea units recalled]
    s4 --> s5[5 Platform stores the score and schedules the next recall]
    s5 --> s6[6 Learner writes a summary of the unit]
    s6 --> s7[7 One week later the learner does both again]
    s7 --> s8[8 History shows both attempts side by side]
    s8 --> s9[9 Weak points show the items with most wrong answers]
```

1. The Today section shows a unit, for example "Preterite of regular verbs", as due for recall.
2. The learner records a spoken recall of the unit without the text.
3. The platform transcribes the recording on the computer.
4. The platform shows the unit split into idea units. The learner marks the idea units that the recall contains.
5. The platform stores the count as the recall score and schedules the next recall of the unit.
6. The learner writes a short summary of the unit.
7. One week later, the learner records a recall and writes a summary of the same unit again.
8. The learner opens the history of the unit and puts the two attempts side by side.
9. The learner sees the weak points of the unit: the items with the most wrong answers.

### J4. A practice test with feedback

```mermaid
flowchart TB
    s1[1 Learner starts a test on a part of the path] --> s2[2 Platform builds the test from the items]
    s2 --> s3[3 Learner answers and gives a confidence rating]
    s3 --> s4[4 Platform grades each answer by rule or by self-rating]
    s4 --> s5[5 Platform shows the correct answer and the source link]
    s5 --> s6[6 Learner opens the source passage]
    s6 --> s7[7 Learner flags a wrong item]
    s7 --> s8[8 Progress shows the score and the calibration]
```

1. The learner starts a test on a part of the path, for example the units of week 3.
2. The platform builds the test from the learning items of those units.
3. The learner answers each question and marks it "sure" or "not sure".
4. The platform grades each answer with a fixed rule, or asks the learner to rate the answer against a reference answer.
5. The platform shows the correct answer and the link to its source unit.
6. The learner opens the link and reads the passage that the item cites.
7. The learner finds an item whose answer is wrong and flags it with a short reason.
8. The Progress section shows the score of the week and the confidence against the share of correct answers.

### J5. Less study time than the target: the roadmap adapts

The target is 30 minutes per day. The learner studies about 15 minutes per day for two weeks. The path has no deadline.

```mermaid
flowchart TB
    s1[1 Learner studies less than the target for 14 days] --> s2[2 Platform measures the active time each day]
    s2 --> s3[3 Platform compares the 14-day mean with the target]
    s3 --> s4[4 Platform estimates task minutes from measured times]
    s4 --> s5[5 Platform fits new items and retention to the real time]
    s5 --> s6[6 Plan shows the next days at 15 minutes, no warning]
    s6 --> s7[7 Learner opens the time details: target 30, actual 15]
```

1. The learner studies about 15 minutes per day for 14 days.
2. The platform measures the active time of each day.
3. The platform finds that the mean of the last 14 days is less than the target.
4. The platform estimates the minutes of each task from the measured times of the learner.
5. The platform lowers the number of new items per day and sets the highest retention that fits the time.
6. The Plan section shows the next days at about 15 minutes, with no message that the learner is behind.
7. The learner opens the time details and sees the target of 30 minutes and the actual value of 15 minutes, and the extra minutes per day of a higher retention.

### J6. A deadline at risk

The learner has a test in 60 days and studies less than the path needs.

```mermaid
flowchart TB
    s1[1 Platform computes the daily minutes the deadline needs] --> s2[2 Actual time is less than needed]
    s2 --> s3[3 Plan shows a warning with the minutes needed]
    s3 --> s4[4 Progress shows the predicted retention at the deadline]
    s4 --> s5{5 Learner decides}
    s5 -->|more time| s6[6 Learner raises the time target]
    s5 -->|less content| s7[7 Agent writes a shorter path version]
    s6 --> s8[8 Platform keeps review intervals inside the deadline]
    s7 --> s8
```

1. The platform computes the daily minutes needed to finish the path before the deadline.
2. The actual study time is less than the minutes needed.
3. The Plan section shows a warning with the daily minutes needed.
4. The Progress section shows the predicted retention today and at the deadline.
5. The learner decides between more time and less content.
6. For more time, the learner raises the time target in the Path setup section.
7. For less content, the learner asks the agent for a shorter path. The agent writes a new path version. The platform keeps the inputs and the review state of each item that stays.
8. In both cases, the platform keeps each review interval inside the days left before the deadline.

### J7. The agent continues the work later by reading the records

Two weeks after J1, the learner asks the agent to improve the material.

```mermaid
flowchart TB
    s1[1 Learner asks the agent to continue] --> s2[2 Agent reads the subject record]
    s2 --> s3[3 Agent reads the learner record of the path]
    s3 --> s4[4 Agent reads what changed since its last visit]
    s4 --> s5[5 Agent reads the flagged items and fixes them]
    s5 --> s6[6 Agent reads the weak points and their units]
    s6 --> s7[7 Agent adds items on the weak points]
    s7 --> s8[8 Agent writes items for the next units of the path]
    s8 --> s9[9 Next session shows the new items]
```

1. The learner asks the agent to continue the work on the Spanish path.
2. The agent reads the subject record: sources, units and paths.
3. The agent reads the learner record of the path: goal, inputs, grades, progress, review states and study time.
4. The agent reads only what changed since its last visit: new inputs, new flags and path changes.
5. The agent reads the flagged items, corrects or removes them, and marks each flag as handled.
6. The agent reads the weak points and the text of their units.
7. The agent adds new items on the weak points, each with citations.
8. The agent writes the items of the next units of the path, before the sessions need them.
9. The next prepared session contains the new items.

### J8. Add a new source to an active path

The learner finds a good podcast series and wants it in the path.

```mermaid
flowchart TB
    s1[1 Learner gives the agent the new source] --> s2[2 Agent adds the source]
    s2 --> s3[3 Platform records the origin and builds the units]
    s3 --> s4[4 Agent reads the ingestion report]
    s4 --> s5[5 Agent finds units related to the path units]
    s5 --> s6[6 Agent writes unit cards for the new units]
    s6 --> s7[7 Agent writes a new path version with the new units]
    s7 --> s8[8 Platform keeps the inputs and review state of old items]
    s8 --> s9[9 Learner sees the new source in Corpus and Plan]
```

1. The learner gives the agent the URL of the new source.
2. The agent adds the source to the corpus of the subject.
3. The platform records the origin, extracts the transcript and builds the units.
4. The agent reads the ingestion report and corrects the structure if necessary.
5. The agent asks for the units of the path that are related to the new units, to find overlaps and new content.
6. The agent writes unit cards for the new units that the goal needs.
7. The agent writes a new version of the path with the new units in their place, and adds their items.
8. The platform keeps the inputs and the review state of each item that stays in the path.
9. The learner sees the new source in the Corpus section and the new units in the Plan section.

### J9. A code exercise with an offline grader

The learner studies programming. The agent is not connected. The item types for code and for rubrics are installed.

```mermaid
flowchart TB
    s1[1 Today shows a code exercise of the unit Loops] --> s2[2 Learner writes the function in the editor]
    s2 --> s3[3 Code runner plugin runs the tests in a sandbox]
    s3 --> s4[4 Platform shows each visible test and the hidden count]
    s4 --> s5[5 Platform maps the score to a rating and schedules the item]
    s5 --> s6[6 Learner adds a photo of a drawn flowchart and rates the rubric]
    s6 --> s7[7 Platform stores the self-grade and shows the next item at once]
    s7 --> s8[8 Later the agent reads the review queue and writes an agent grade]
    s8 --> s9[9 History shows the self-grade and the agent grade side by side]
```

1. The Today section shows a code exercise of the unit "Loops": write a function that sums a list.
2. The learner writes the function in the editor, with syntax highlight.
3. The code-runner plugin for the language runs the code against the tests of the item, in a sandbox.
4. The platform shows the result and the message of each visible test, and the count of passed hidden tests.
5. The platform maps the share of passed tests to the FSRS rating and schedules the item.
6. The next item asks for a flowchart of the function. The learner draws it on paper, adds a photo, and rates each criterion of the rubric.
7. The platform stores the self-grade, updates the schedule and shows the next item at once.
8. Later, the learner works with the agent. The agent reads the review queue and writes a grade per criterion with a comment.
9. The learner opens the history of the item and sees the self-grade and the agent grade side by side.

## 5. Trace to the system requirements

### 5.1 Trace table

| Step | System requirements | Gap |
|---|---|---|
| J1.1 | `SYS_STUDY_PathGoal`, `SYS_STUDY_TimeTarget` | |
| J1.2 | `SYS_STUDY_SourceDownload`, `SYS_STUDY_ApiOperations` | |
| J1.3 | `SYS_STUDY_RawCorpus`, `SYS_STUDY_OriginRecord` | |
| J1.4 | `SYS_STUDY_TextExtraction`, `SYS_STUDY_UnitSplit` | |
| J1.5 | `SYS_STUDY_IngestReport`, `SYS_STUDY_StructureEdit` | G1, G2 |
| J1.6 | `SYS_STUDY_CorpusOutline`, `SYS_STUDY_UnitRead`, `SYS_STUDY_CorpusSearch` | |
| J1.7 | `SYS_STUDY_UnitCard`, `SYS_STUDY_VerifyCitation` | |
| J1.8 | `SYS_STUDY_RelatedUnits` | |
| J1.9 | `SYS_STUDY_PathSchema`, `SYS_STUDY_PathAccept`, `SYS_STUDY_PathErrors`, `SYS_STUDY_PathGoal`, `SYS_STUDY_PathUnits`, `SYS_STUDY_TimeTarget` | |
| J1.10 | `SYS_STUDY_AgentItems`, `SYS_STUDY_ItemSourceLink`, `SYS_STUDY_NarrationText` | |
| J1.11 | `SYS_STUDY_VerifyCitation`, `SYS_STUDY_ItemCitationCheck` | G3 |
| J1.12 | `SYS_STUDY_SpeechAhead`, `SYS_STUDY_LocalSpeech`, `SYS_STUDY_SessionPrebuild` | |
| J1.13 | `SYS_STUDY_PathAccept`, `SYS_STUDY_PathChoice`, `SYS_STUDY_SessionStart`, `SYS_STUDY_PathSettingsView`, `SYS_STUDY_CorpusView` | G4, G8 |
| J2.1 | `SYS_STUDY_LoopbackServer`, `SYS_STUDY_PrivateNetworkAccess`, `SYS_STUDY_PhoneLayout` | |
| J2.2 | `SYS_STUDY_SessionPrebuild`, `SYS_STUDY_SessionStart`, `SYS_STUDY_StudyOffline` | |
| J2.3 | `SYS_STUDY_CardSection`, `SYS_STUDY_RecallFirst`, `SYS_STUDY_ItemFsrs`, `SYS_STUDY_DesiredRetention` | |
| J2.4 | `SYS_STUDY_RelearningCriterion`, `SYS_STUDY_GradedRating` | |
| J2.5 | `SYS_STUDY_Pretest` | |
| J2.6 | `SYS_STUDY_NarrationPlayback`, `SYS_STUDY_ReadSection`, `SYS_STUDY_MediaSection` | |
| J2.7 | `SYS_STUDY_ExercisesAndTests`, `SYS_STUDY_AnswerFeedback` | |
| J2.8 | `SYS_STUDY_ActiveTime` | |
| J2.9 | `SYS_STUDY_InputRecord`, `SYS_STUDY_ItemFsrs` | |
| J3.1 | `SYS_STUDY_UnitMemoryModel`, `SYS_STUDY_SessionPrebuild` | |
| J3.2 | `SYS_STUDY_AudioRecall` | |
| J3.3 | `SYS_STUDY_AudioRecall` | |
| J3.4 | `SYS_STUDY_IdeaUnitRecall` | |
| J3.5 | `SYS_STUDY_IdeaUnitRecall`, `SYS_STUDY_UnitMemoryModel`, `SYS_STUDY_InputRecord` | |
| J3.6 | `SYS_STUDY_WrittenInput` | |
| J3.7 | `SYS_STUDY_InputRecord` | |
| J3.8 | `SYS_STUDY_InputHistory` | |
| J3.9 | `SYS_STUDY_WeakPoints` | |
| J4.1 | `SYS_STUDY_ExercisesAndTests` | |
| J4.2 | `SYS_STUDY_ExercisesAndTests` | |
| J4.3 | `SYS_STUDY_ConfidenceRating` | |
| J4.4 | `SYS_STUDY_ExercisesAndTests`, `SYS_STUDY_GradedRating` | |
| J4.5 | `SYS_STUDY_AnswerFeedback` | |
| J4.6 | `SYS_STUDY_SourceLinkView`, `SYS_STUDY_ItemSourceLink` | |
| J4.7 | `SYS_STUDY_ItemFlag` | G5 |
| J4.8 | `SYS_STUDY_ProgressSeries`, `SYS_STUDY_Calibration`, `SYS_STUDY_ProgressFromRecords` | |
| J5.1 | `SYS_STUDY_ActiveTime` | |
| J5.2 | `SYS_STUDY_ActiveTime` | |
| J5.3 | `SYS_STUDY_RoadmapFit` | |
| J5.4 | `SYS_STUDY_TaskEstimates` | |
| J5.5 | `SYS_STUDY_NewContentFromCapacity`, `SYS_STUDY_RetentionFromBudget`, `SYS_STUDY_BacklogOrder`, `SYS_STUDY_LoadBalance` | |
| J5.6 | `SYS_STUDY_RoadmapFit`, `SYS_STUDY_RoadmapView` | G6 |
| J5.7 | `SYS_STUDY_TimeDetails`, `SYS_STUDY_RetentionFromBudget` | |
| J6.1 | `SYS_STUDY_DeadlineNeed`, `SYS_STUDY_TaskEstimates` | |
| J6.2 | `SYS_STUDY_DeadlineAlert` | |
| J6.3 | `SYS_STUDY_DeadlineAlert`, `SYS_STUDY_RoadmapView` | G6 |
| J6.4 | `SYS_STUDY_PredictedRetention` | |
| J6.5 | none (a decision of the learner) | |
| J6.6 | `SYS_STUDY_TimeTarget`, `SYS_STUDY_PathSettingsView` | G4 |
| J6.7 | `SYS_STUDY_PathUpdate`, `SYS_STUDY_PathAccept` | |
| J6.8 | `SYS_STUDY_DeadlineCap` | |
| J7.1 | `SYS_STUDY_AgentGuide` | |
| J7.2 | `SYS_STUDY_SubjectRecordApi` | |
| J7.3 | `SYS_STUDY_LearnerRecordApi` | |
| J7.4 | `SYS_STUDY_RecordsSince` | G7 |
| J7.5 | `SYS_STUDY_ItemFlag` | G5 |
| J7.6 | `SYS_STUDY_WeakPoints`, `SYS_STUDY_UnitRead` | |
| J7.7 | `SYS_STUDY_AgentItems`, `SYS_STUDY_VerifyCitation` | |
| J7.8 | `SYS_STUDY_AgentItems`, `SYS_STUDY_NarrationText` | |
| J7.9 | `SYS_STUDY_AgentItems`, `SYS_STUDY_SessionPrebuild` | |
| J8.1 | none (the agent conversation) | |
| J8.2 | `SYS_STUDY_SourceDownload`, `SYS_STUDY_RawCorpus` | |
| J8.3 | `SYS_STUDY_OriginRecord`, `SYS_STUDY_TextExtraction`, `SYS_STUDY_UnitSplit` | |
| J8.4 | `SYS_STUDY_IngestReport`, `SYS_STUDY_StructureEdit` | G1, G2 |
| J8.5 | `SYS_STUDY_RelatedUnits` | |
| J8.6 | `SYS_STUDY_UnitCard` | |
| J8.7 | `SYS_STUDY_PathUpdate`, `SYS_STUDY_AgentItems` | |
| J8.8 | `SYS_STUDY_PathUpdate` | |
| J8.9 | `SYS_STUDY_PathUnits`, `SYS_STUDY_RoadmapView`, `SYS_STUDY_CorpusView` | G6, G8 |
| J9.1 | `SYS_STUDY_SessionPrebuild`, `SYS_STUDY_DeviceNeeds`, `SYS_STUDY_RichText` | |
| J9.2 | `SYS_STUDY_CodeItem` | |
| J9.3 | `SYS_STUDY_CodeItem`, `SYS_STUDY_CodeSandbox`, `SYS_STUDY_ItemTypePlugin` | |
| J9.4 | `SYS_STUDY_TestFeedback`, `SYS_STUDY_GraderFeedback` | |
| J9.5 | `SYS_STUDY_PartialScore`, `SYS_STUDY_ItemFsrs` | |
| J9.6 | `SYS_STUDY_FileInput`, `SYS_STUDY_Rubric` | |
| J9.7 | `SYS_STUDY_SelfGradeAtOnce`, `SYS_STUDY_InputRecord`, `SYS_STUDY_StudyOffline` | |
| J9.8 | `SYS_STUDY_ReviewQueue`, `SYS_STUDY_AgentGrade` | |
| J9.9 | `SYS_STUDY_AgentGrade`, `SYS_STUDY_InputHistory` | |

### 5.2 Gaps

Each gap was a journey step that no system requirement covered.
The learner accepted all eight gaps on 2026-12-06.
Each requirement is now in the [system requirements](../requirements/system-requirements.md) with the id in the table, marked "(concept)".
The "Gap" column of the trace table keeps the origin of each requirement.

| Gap | Steps | Requirement | Derives from | Status |
|---|---|---|---|---|
| G1 `SYS_STUDY_IngestReport` | J1.5, J8.4 | When the platform finishes the structure of a source, the API shall return an ingestion report with the structure origin, the unit count, the unit sizes, the pages without text and each warning. | `REQ_STUDY_StructureCorpus`, `REQ_STUDY_AgentApi` | Accepted |
| G2 `SYS_STUDY_StructureEdit` | J1.5, J8.4 | When the agent splits, merges, renames or moves a unit through the API, the platform shall store the change with its reason, keep it over a later detection, and map each old unit id to its new unit ids. | `REQ_STUDY_StructureCorpus`, `REQ_STUDY_AgentApi` | Accepted |
| G3 `SYS_STUDY_ItemCitationCheck` | J1.11 | If a learning item that the agent adds has a citation whose quote does not match its passage, then the platform shall reject the item and return a typed error for that citation. | `REQ_STUDY_TraceToSource`, `REQ_STUDY_AgentApi` | Accepted |
| G4 `SYS_STUDY_PathSettingsView` | J1.13, J6.6, J8.9 | The web interface shall show each learning path with its goal and its units, and shall let the learner change its deadline, its time target and its voice settings. | `REQ_STUDY_GoalShapedPath`, `REQ_STUDY_TimeTarget` | Accepted |
| G5 `SYS_STUDY_ItemFlag` | J4.7, J7.5 | When the learner flags a learning item with a reason, the platform shall remove the item from the scores and from the sessions, and the API shall return the open flags until the agent marks each one handled. | `REQ_STUDY_StructuredInput`, `REQ_STUDY_LearnerRecord` | Accepted |
| G6 `SYS_STUDY_RoadmapView` | J5.6, J6.3, J8.9 | The web interface shall show the roadmap of the next days, each day with its planned tasks, its units and its planned minutes. | `REQ_STUDY_AdaptRoadmap`, `REQ_STUDY_ProgressViews` | Accepted |
| G7 `SYS_STUDY_RecordsSince` | J7.4 | The API shall return the inputs, the flags and the path changes of a learning path since a given date and time. | `REQ_STUDY_LearnerRecord`, `REQ_STUDY_AgentApi` | Accepted |
| G8 `SYS_STUDY_CorpusView` | J1.13, J8.9 | The web interface shall show the sources of a subject, each with its origin and its unit tree. | `REQ_STUDY_SourceOrigin`, `REQ_STUDY_StructureCorpus` | Accepted |

One more point was not a gap in a journey step:

- The glossary now defines the leaf unit as the unit of study.
