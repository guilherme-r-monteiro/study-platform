# Learning engine

The learning engine schedules reviews, builds sessions, grades inputs and keeps the records.
It has no subject rule and makes no language model call ([decision 0010](../decisions/0010-optional-later-agent-grade.md)).
Its rules are pure functions with unit tests. The methods and their evidence are in [../learning-methods.md](../learning-methods.md).

Satisfies: `SYS_STUDY_ItemFsrs`, `SYS_STUDY_RecallFirst`, `SYS_STUDY_DesiredRetention`, `SYS_STUDY_SubjectParameters`, `SYS_STUDY_GradedRating`, `SYS_STUDY_RelearningCriterion`, `SYS_STUDY_UnitMemoryModel`, `SYS_STUDY_DeadlineCap`, `SYS_STUDY_ConfusableInterleave`, `SYS_STUDY_SkillInterleave`, `SYS_STUDY_ItemVariants`, `SYS_STUDY_FadedExamples`, `SYS_STUDY_PartialScore`, `SYS_STUDY_ExercisesAndTests`, `SYS_STUDY_Pretest`, `SYS_STUDY_IdeaUnitRecall`, `SYS_STUDY_Rubric`, `SYS_STUDY_SelfGradeAtOnce`, `SYS_STUDY_AgentGrade`, `SYS_STUDY_SessionPrebuild`, `SYS_STUDY_StudyOffline`, `SYS_STUDY_DeviceNeeds`, `SYS_STUDY_InputRecord`, `SYS_STUDY_ConfidenceRating`, `SYS_STUDY_WeakPoints`, `SYS_STUDY_Calibration`, `SYS_STUDY_ItemFlag`.
Components: `CMP_Scheduler`, `CMP_SessionBuilder`, `CMP_GradeService`, `CMP_InputRecorder`, `CMP_Progress`.
Decisions: [0010](../decisions/0010-optional-later-agent-grade.md), [0020](../decisions/0020-fsrs-for-items-and-units.md).

## 1. Overview

```mermaid
flowchart TB
    path[Active learning path] --> sched[Scheduler: FSRS states of items and units]
    sched --> builder[Session builder: prepared sessions for the next day]
    builder --> session[Session: due items, relearning, pretests, new units, recalls]
    session --> input[Input of the learner]
    input --> grade[Grade service: recipe, worker, self-grade or rubric]
    grade --> record[Input recorder: input, grade, time, context]
    record --> sched
    record --> progress[Progress: scores, retention, calibration, weak points]
    agent[Agent, later, through the API] --> agrade[Agent grade: stored apart, not used by the schedule]
    agrade --> progress
```

## 2. Item scheduling

| Rule | Detail | Requirement |
|---|---|---|
| Model | FSRS-6 through the `fsrs` library (installed, 6.3.4). One FSRS state per item; a template item has one state for all its variants | `SYS_STUDY_ItemFsrs`, `SYS_STUDY_ItemVariants` |
| Desired retention | Per path, 0.90 by default, range 0.80 to 0.95. The planner can lower it to fit the time ([plan-and-time.md](plan-and-time.md)) | `SYS_STUDY_DesiredRetention` |
| Parameters | Default FSRS parameters until the subject has the configured minimum of reviews (default 1,000). Then the optimizer of the FSRS library fits them from the review history, and fits them again each 30 days. The optimizer needs PyTorch, which installs only when a subject needs it ([decision 0024](../decisions/0024-large-packages-on-demand.md)); without it the defaults stay | `SYS_STUDY_SubjectParameters` |
| Graded rating | Wrong is 1, correct is 3. A partial score maps with the thresholds of the item type: below `fail_below` is 1, from `fail_below` to below `pass_at` is 2, from `pass_at` is 3. Response time does not change the rating | `SYS_STUDY_GradedRating`, `SYS_STUDY_PartialScore` |
| Self rating | Self-rated types give the rating 1 to 4 of the learner | `SYS_STUDY_ExercisesAndTests` |
| Rubric | The self-grade of the rubric is a score from 0 to 1, mapped like a partial score. The agent grade never changes the schedule | `SYS_STUDY_Rubric`, `SYS_STUDY_AgentGrade` |
| Deadline cap | Where the path has a deadline, each interval is at most the days left before it | `SYS_STUDY_DeadlineCap` |
| Contexts | `review` and `test` inputs update the schedule. `pretest` inputs do not, and stay out of progress scores | `SYS_STUDY_Pretest` |
| Flags | A flagged item leaves the scores and the sessions until the agent handles the flag | `SYS_STUDY_ItemFlag` |

## 3. Unit recall

A leaf unit has its own FSRS state for its recall review (`SYS_STUDY_UnitMemoryModel`). It replaces the hand-made topic-cycle intervals of the existing installation ([decision 0020](../decisions/0020-fsrs-for-items-and-units.md)).

```mermaid
flowchart TB
    due[Unit is due for recall] --> rec[Learner recalls without the text: speaks or writes]
    rec --> trans[Spoken recall is transcribed on the computer]
    trans --> ideas[Platform shows the unit as idea units, with the transcript]
    ideas --> mark[Learner marks each idea unit that the recall holds]
    mark --> score[Recall score: marked count / idea unit count]
    score --> rating[Rating: below 0.5 is 1; below 0.75 is 2; below 0.9 is 3; else 4]
    rating --> fsrs[FSRS state of the unit: next recall date]
```

| Rule | Detail |
|---|---|
| Idea units | A list of short statements per leaf unit, each citing passages. The agent writes them with the unit card. Without them, the passages of the unit are the idea units (`SYS_STUDY_IdeaUnitRecall`) |
| Recall score | A count, so it traces to rows. The rating thresholds are parameters |
| First recall | The first recall is due one day after the first study of the unit |
| Same deadline cap | As for items |

## 4. Grading

```mermaid
flowchart TB
    input[Input] --> kind{Grade of the item type}
    kind -->|recipe| recipe[Grade library on the server]
    kind -->|worker function| worker[Plugin worker]
    kind -->|audio grader| audio[Audio grader worker]
    kind -->|self| self[Learner rates against the reference]
    kind -->|rubric| rubric[Learner gives a level per criterion]
    recipe --> result[Score, feedback, steps, criteria]
    worker --> result
    audio --> result
    self --> result
    rubric --> result
    result --> store[Stored with the input; next item at once]
```

| Rule | Detail | Requirement |
|---|---|---|
| At once | Every grade comes from the computer of the learner, in the request. No grade waits for the agent | `SYS_STUDY_SelfGradeAtOnce`, `SYS_STUDY_StudyOffline` |
| Feedback | After a graded answer, the response holds the correct answer, the feedback of the grade and the link to the source unit | `SYS_STUDY_AnswerFeedback`, `SYS_STUDY_GraderFeedback` |
| Steps | A steps item stores the score of each step with the input | `SYS_STUDY_StepItems` |
| Fading | A worked example hides step k in its next review when the learner solved step k correctly the configured number of times (default 2). The count comes from the stored step scores | `SYS_STUDY_FadedExamples` |
| Agent grade | `put_agent_grade` stores a level per criterion and a comment in `grade` with `grader = agent`, apart from the self-grade | `SYS_STUDY_AgentGrade` |
| Confidence | Test items ask for "sure" or "not sure" before the feedback, stored with the input | `SYS_STUDY_ConfidenceRating` |

## 5. Session building

The session builder runs as a job each night, and again after each change of the path or its items (`SYS_STUDY_SessionPrebuild`).
It stores each prepared session with its items, their order, the variant parameters of template items and the media links.

| Step | Rule | Requirement |
|---|---|---|
| 1. Device | Keep only items whose type needs are met by the device of the session: phone or computer | `SYS_STUDY_DeviceNeeds` |
| 2. Due reviews | Due items and due unit recalls, ordered by the planner (lowest predicted retention first when time is short) | `SYS_STUDY_BacklogOrder` |
| 3. Agent items | New items that the agent added, for units already started | `SYS_STUDY_AgentItems` |
| 4. New units | The next units of the path, as many as the planner allows; each new unit starts with a pretest offer on its items | `SYS_STUDY_Pretest`, `SYS_STUDY_NewContentFromCapacity` |
| 5. Groups | Items of a `confusable` group or a `skill` group are mixed in one block; other items keep the scheduler order | `SYS_STUDY_ConfusableInterleave`, `SYS_STUDY_SkillInterleave` |
| 6. Speech | Each narration in the session has its speech file ready before the session starts | `SYS_STUDY_SpeechAhead` |

Two prepared sessions exist per day: one for the phone and one for the computer. The Today section picks the one for the device.

**In the session.** A wrong answer puts the item back in the same session, after at least 3 other items. The item stays in the session until the learner recalls it correctly the configured number of times: 3 for a new item, 1 for a reviewed item (`SYS_STUDY_RelearningCriterion`).
Each review shows the prompt and asks for the answer before it shows the answer (`SYS_STUDY_RecallFirst`).

## 6. Input records

Each input stores its kind, its content or file, its date and time, its duration, its item, its unit, its context, its confidence and its grade (`SYS_STUDY_InputRecord`).

| View | Rule | Requirement |
|---|---|---|
| History | Inputs of one item or unit in time order; two chosen attempts side by side | `SYS_STUDY_InputHistory` |
| Weak points | Items of a unit ranked by their count of wrong answers in `review` and `test` contexts | `SYS_STUDY_WeakPoints` |
| Calibration | Per part of the path: share of correct answers among "sure" answers, and among "not sure" answers | `SYS_STUDY_Calibration` |
