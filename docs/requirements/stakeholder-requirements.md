# Stakeholder requirements

Status: proposal for review. Date: 2026-12-06.

## 1. Stakeholder

The platform has one stakeholder: the **learner**.

The learner studies a subject for personal interest, for a goal, or for a deadline.
The learner most likely works with an AI agent of their choice, from any vendor.
The agent uses the backend API of the platform to set up and update learning paths.
The learner uses the platform on a computer and on a phone to study.

## 2. Workflow

```mermaid
flowchart TB
    install[Install from GitHub] --> collect[Agent collects the corpus]
    collect --> structure[Platform structures the corpus]
    structure --> path[Learner and agent define the learning path]
    path --> study[Learner studies, practices and gives input]
    study --> record[Platform records and compares the input]
    record --> adapt[Platform adapts the roadmap]
    adapt --> study
    record --> path
```

## 3. Requirements

Each requirement is an EARS statement.
"The platform" is the study platform in this repository.
"The agent" is the AI agent that the learner uses.

### Installation and access

| Id | Requirement |
|---|---|
| `REQ_STUDY_LocalInstall` | The platform shall install from its GitHub repository and run on the computer of the learner. |
| `REQ_STUDY_PhoneAccess` | The platform shall be available on the phone of the learner through a private network (VPN). |
| `REQ_STUDY_AgentApi` | The platform shall provide a backend API that the agent uses to collect the corpus, build learning paths and read the records. |

### Corpus

| Id | Requirement |
|---|---|
| `REQ_STUDY_CollectCorpus` | The platform shall provide tools that download sources (books, PDFs, audiobooks, courses, videos) and keep them as the raw corpus of a subject. |
| `REQ_STUDY_SourceOrigin` | When a source enters the corpus, the platform shall record its origin. |
| `REQ_STUDY_StructureCorpus` | The platform shall structure the raw corpus into units that a learning path uses. |
| `REQ_STUDY_TraceToSource` | The platform shall link each learning item to the part of the corpus that it comes from. |

### Learning path

| Id | Requirement |
|---|---|
| `REQ_STUDY_PathFormat` | The platform shall define the format of a learning path, and shall accept each learning path that the agent writes in that format. |
| `REQ_STUDY_GoalShapedPath` | The platform shall keep the goal of the learner with each learning path, and the path shall contain the parts of the corpus that the goal needs. |
| `REQ_STUDY_ValidatedTechniques` | The platform shall schedule reviews with spaced repetition and shall start each review with active recall. |

### Study and input

| Id | Requirement |
|---|---|
| `REQ_STUDY_StudySections` | The platform shall provide study sections to read, listen, watch and review cards. |
| `REQ_STUDY_InputSections` | The platform shall provide input sections to record active recall, write, do exercises, take tests and debate freely. |
| `REQ_STUDY_PracticeSkills` | The platform shall provide practice sections in which the learner solves, builds, draws or performs with tools and gets feedback. |
| `REQ_STUDY_StructuredInput` | When the learner gives an input, the platform shall store it in a structured form, linked to the learning item and to the corpus. |
| `REQ_STUDY_CompareInputs` | The platform shall show the inputs of the learner for the same item in time order, to find weak points and to measure understanding. |
| `REQ_STUDY_ReadyAhead` | The platform shall prepare the material and the questions of the next sessions ahead of time, so that a session starts at once on the phone. |

### Progress and time

| Id | Requirement |
|---|---|
| `REQ_STUDY_ProgressViews` | The platform shall show the progress of the learner over time, for each part of the learning path. |
| `REQ_STUDY_TimeTarget` | The platform shall keep a time target and the actual study time in the background, and shall show both values when the learner asks. |
| `REQ_STUDY_AdaptRoadmap` | When the actual study time is less than the time target, the platform shall restructure the roadmap to fit the actual time. |
| `REQ_STUDY_DeadlineWarning` | Where a learning path has a deadline, when the learner is not on track for the deadline, the platform shall warn the learner and suggest the daily time needed. |

### Records for the agent

| Id | Requirement |
|---|---|
| `REQ_STUDY_LearnerRecord` | The platform shall keep a record of the subject and of the learner (goal, inputs, progress), and shall give the agent access to both through the API. |

## 4. Acceptance scenarios

Each scenario names the requirements it validates.
The "Then" steps are checks in the browser, so a Playwright test can drive each scenario.
The examples use Spanish as the subject. The practice scenario uses a programming subject.

```gherkin
Feature: Learning path setup

  # VAL_STUDY_SetUpPathWithAgent validates REQ_STUDY_LocalInstall, REQ_STUDY_AgentApi,
  #   REQ_STUDY_CollectCorpus, REQ_STUDY_SourceOrigin, REQ_STUDY_StructureCorpus,
  #   REQ_STUDY_PathFormat, REQ_STUDY_GoalShapedPath
  Scenario: VAL_STUDY_SetUpPathWithAgent
    Given the platform is installed from GitHub and runs on the computer of the learner
    And the learner asks the agent to set up a Spanish learning path for travel
    When the agent downloads a book, a PDF, an audiobook and a video through the API
    And the agent structures the corpus and writes the learning path through the API
    Then the browser shows the "Spanish" learning path with the goal "travel"
    And the corpus page lists the 4 sources, each with its origin
    And each source shows its units
    And the first study session can start

  # VAL_STUDY_GoalShapesPath validates REQ_STUDY_GoalShapedPath, REQ_STUDY_PathFormat
  Scenario: VAL_STUDY_GoalShapesPath
    Given a Spanish corpus with units for travel and units for a written test
    When the agent writes one learning path with the goal "travel"
    And the agent writes one learning path with the goal "written test"
    Then each learning path shows its goal
    And each learning path contains only the units that its goal needs

  # VAL_STUDY_ItemTracesToSource validates REQ_STUDY_TraceToSource, REQ_STUDY_SourceOrigin
  Scenario: VAL_STUDY_ItemTracesToSource
    Given a Spanish learning path with questions and cards
    When the learner opens the source link of a question
    Then the browser shows the unit of the corpus that the question comes from
    And the unit shows the origin of its source

Feature: Study

  # VAL_STUDY_PhoneSession validates REQ_STUDY_PhoneAccess, REQ_STUDY_ReadyAhead,
  #   REQ_STUDY_StudySections
  Scenario: VAL_STUDY_PhoneSession
    Given a Spanish learning path with prepared sessions
    And the agent is not connected
    When the learner opens the platform on a phone through the private network
    Then the next session starts at once
    And the session has sections to read, listen, watch and review cards
    And the pages fit the screen of the phone

  # VAL_STUDY_SpacedReview validates REQ_STUDY_ValidatedTechniques
  Scenario: VAL_STUDY_SpacedReview
    Given a new Spanish card
    When the card is due
    Then the platform asks the learner to recall the answer before it shows the answer
    When the learner rates the card "good" on three due dates
    Then each review interval is longer than the one before

  # VAL_STUDY_InputsStoredAndCompared validates REQ_STUDY_InputSections,
  #   REQ_STUDY_StructuredInput, REQ_STUDY_CompareInputs
  Scenario: VAL_STUDY_InputsStoredAndCompared
    Given a Spanish unit about verbs in the past tense
    When the learner records an audio recall of the unit
    And the learner writes a summary of the unit
    And the learner does the exercises and the test of the unit
    And one week later the learner does the same inputs again
    Then the history of the unit shows each input with its date, its item and its source link
    And the history shows the two attempts side by side
    And the items with the most wrong answers appear as weak points

  # VAL_STUDY_FreeDebate validates REQ_STUDY_InputSections, REQ_STUDY_StructuredInput
  Scenario: VAL_STUDY_FreeDebate
    Given a Spanish unit about ordering food
    When the learner writes a free debate about the unit
    Then the debate is stored with its date and linked to the unit

  # VAL_STUDY_PracticeWithFeedback validates REQ_STUDY_PracticeSkills
  Scenario: VAL_STUDY_PracticeWithFeedback
    Given a programming learning path with a code exercise and a design task with a rubric
    And the agent is not connected
    When the learner writes the code of the exercise in the browser and submits it
    Then the browser shows the result of each test at once
    When the learner adds a photo of a drawn design and rates each criterion of the rubric
    Then the browser shows the self-grade and the next item at once
    When the agent later writes a grade for the design through the API
    Then the history of the item shows the self-grade and the agent grade side by side

  # VAL_STUDY_ProgressOverTime validates REQ_STUDY_ProgressViews
  Scenario: VAL_STUDY_ProgressOverTime
    Given test answers of the learner on 3 different weeks
    When the learner opens the progress page
    Then the page shows the score per week for each part of the learning path

Feature: Time and roadmap

  # VAL_STUDY_ShortfallRestructures validates REQ_STUDY_TimeTarget, REQ_STUDY_AdaptRoadmap
  Scenario: VAL_STUDY_ShortfallRestructures
    Given a Spanish learning path with a time target of 30 minutes per day and no deadline
    And the learner studied 15 minutes per day for 14 days
    When the learner opens the roadmap
    Then the roadmap fits 15 minutes per day
    And the page shows no message that the learner is behind
    When the learner opens the time details
    Then the page shows the target of 30 minutes and the actual value of 15 minutes

  # VAL_STUDY_DeadlineWarning validates REQ_STUDY_DeadlineWarning, REQ_STUDY_TimeTarget
  Scenario: VAL_STUDY_DeadlineWarning
    Given a Spanish learning path with a test deadline in 60 days
    And the learner studies less time than the path needs to finish before the deadline
    When the learner opens the roadmap
    Then the page warns that the learner is not on track for the deadline
    And the page suggests the daily time needed to finish before the deadline

Feature: Records for the agent

  # VAL_STUDY_AgentReadsRecords validates REQ_STUDY_LearnerRecord, REQ_STUDY_AgentApi
  Scenario: VAL_STUDY_AgentReadsRecords
    Given a Spanish learning path with two weeks of inputs
    When the agent reads the records through the API
    Then the agent gets the corpus, the goal, the inputs and the progress of the learner
    When the agent adds questions about the weak points through the API
    Then the browser shows the new questions in the next session
```

## 5. Coverage

| Requirement | Scenarios |
|---|---|
| `REQ_STUDY_LocalInstall` | `VAL_STUDY_SetUpPathWithAgent` |
| `REQ_STUDY_PhoneAccess` | `VAL_STUDY_PhoneSession` |
| `REQ_STUDY_AgentApi` | `VAL_STUDY_SetUpPathWithAgent`, `VAL_STUDY_AgentReadsRecords` |
| `REQ_STUDY_CollectCorpus` | `VAL_STUDY_SetUpPathWithAgent` |
| `REQ_STUDY_SourceOrigin` | `VAL_STUDY_SetUpPathWithAgent`, `VAL_STUDY_ItemTracesToSource` |
| `REQ_STUDY_StructureCorpus` | `VAL_STUDY_SetUpPathWithAgent` |
| `REQ_STUDY_TraceToSource` | `VAL_STUDY_ItemTracesToSource` |
| `REQ_STUDY_PathFormat` | `VAL_STUDY_SetUpPathWithAgent`, `VAL_STUDY_GoalShapesPath` |
| `REQ_STUDY_GoalShapedPath` | `VAL_STUDY_SetUpPathWithAgent`, `VAL_STUDY_GoalShapesPath` |
| `REQ_STUDY_ValidatedTechniques` | `VAL_STUDY_SpacedReview` |
| `REQ_STUDY_StudySections` | `VAL_STUDY_PhoneSession` |
| `REQ_STUDY_InputSections` | `VAL_STUDY_InputsStoredAndCompared`, `VAL_STUDY_FreeDebate` |
| `REQ_STUDY_PracticeSkills` | `VAL_STUDY_PracticeWithFeedback` |
| `REQ_STUDY_StructuredInput` | `VAL_STUDY_InputsStoredAndCompared`, `VAL_STUDY_FreeDebate` |
| `REQ_STUDY_CompareInputs` | `VAL_STUDY_InputsStoredAndCompared` |
| `REQ_STUDY_ReadyAhead` | `VAL_STUDY_PhoneSession` |
| `REQ_STUDY_ProgressViews` | `VAL_STUDY_ProgressOverTime` |
| `REQ_STUDY_TimeTarget` | `VAL_STUDY_ShortfallRestructures`, `VAL_STUDY_DeadlineWarning` |
| `REQ_STUDY_AdaptRoadmap` | `VAL_STUDY_ShortfallRestructures` |
| `REQ_STUDY_DeadlineWarning` | `VAL_STUDY_DeadlineWarning` |
| `REQ_STUDY_LearnerRecord` | `VAL_STUDY_AgentReadsRecords` |
