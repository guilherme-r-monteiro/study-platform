# Stakeholder requirements

Status: proposal for review. Date: 2026-12-06.

## 1. Stakeholders

| Stakeholder | Who | Main concern |
|---|---|---|
| Learner | The person who studies. Today: one family member who prepares for the PSCPP exam (November 2027) | Learn a subject in the time available and see the progress |
| Learning-path author | The person who sets up a new learning path with Claude. Can be the learner | Turn a corpus and a goal into a learning path without a platform change |
| Public user | A person who installs the platform from GitHub in the future | Install it, set up own learning paths, keep own data private |
| Contributor | A person who adds a platform feature in the future | Add a feature once, for all learning paths, with tests |

The current PSCPP installation and its data are a concern of the learner.

## 2. Requirements

Each requirement is an EARS statement. "The platform" is the study platform in this repository.

### Learner

| Id | Requirement |
|---|---|
| `REQ_STUDY_ChooseLearningPath` | The platform shall let the learner choose which installed learning path to study. |
| `REQ_STUDY_SetTimeBudget` | The platform shall let the learner set how much time to study on each day. |
| `REQ_STUDY_AdaptPlanToTime` | When a study session ends, the platform shall adapt the study plan to the time that the learner really spent. |
| `REQ_STUDY_ActiveReading` | The platform shall let the learner read the corpus of the learning path on a computer and on a phone, and shall record the reading. |
| `REQ_STUDY_ActiveRecall` | When the learner reviews a topic, the platform shall ask the learner to recall the topic before the review and shall record how much the learner recalled. |
| `REQ_STUDY_SpacedRepetition` | The platform shall schedule each item and each topic for review at intervals that grow with retention. |
| `REQ_STUDY_PracticeTests` | The platform shall let the learner take practice tests and shall grade each answer at once. |
| `REQ_STUDY_TrackProgress` | The platform shall show the performance of the learner over time, for each part of the learning path. |
| `REQ_STUDY_TraceableNumbers` | The platform shall show only values that the learner can trace to recorded study events. |
| `REQ_STUDY_StudyWithoutLLM` | The platform shall run study sessions, scheduling, recall, tests and progress without an LLM. |
| `REQ_STUDY_KeepExistingData` | While the platform changes, the platform shall keep the PSCPP installation usable with all its recorded data. |
| `REQ_STUDY_PrivateLocalData` | The platform shall keep study data, corpus files and recordings on the computer of the learner. |
| `REQ_STUDY_OwnRecordings` | Where a learning path uses audio, the platform shall let the learner record, play and transcribe recordings on the computer of the learner. |

### Learning-path author

| Id | Requirement |
|---|---|
| `REQ_STUDY_BlueprintContract` | The platform shall define the format, the contract and the setup steps that a new learning path fills. |
| `REQ_STUDY_NoPlatformChangeForPath` | When a new learning path is set up, the platform shall need no change to its code. |
| `REQ_STUDY_SetupWithClaude` | The platform shall let the author set up a learning path with Claude through a defined set of setup tools. |
| `REQ_STUDY_ClaudeSetupOnly` | The platform shall give Claude access to setup operations only. |
| `REQ_STUDY_ValidateBeforeUse` | If a learning-path definition has an error, then the platform shall refuse the definition and report each error. |
| `REQ_STUDY_ExtendPath` | When the author changes an active learning path, the platform shall keep the study history of the learner. |

### Public user

| Id | Requirement |
|---|---|
| `REQ_STUDY_SimpleInstall` | The platform shall run on one computer with one command, with no external service. |
| `REQ_STUDY_PublicRepository` | The platform shall have English documentation and no personal or copyrighted data in its repository. |

### Contributor

| Id | Requirement |
|---|---|
| `REQ_STUDY_EasyFeatureAddition` | The platform shall let a contributor add a feature once for all learning paths, with tests that need no running service. |

## 3. Acceptance scenarios

Each scenario names the requirements it validates.

```gherkin
Feature: Learner
  # VAL_STUDY_SwitchPath validates REQ_STUDY_ChooseLearningPath
  Scenario: VAL_STUDY_SwitchPath
    Given two active learning paths "pscpp" and "test-path"
    When the learner selects "test-path" in the web UI
    Then the reader, the plan, the reviews and the progress show only "test-path" data

  # VAL_STUDY_PlanFitsBudget validates REQ_STUDY_SetTimeBudget
  Scenario: VAL_STUDY_PlanFitsBudget
    Given the learner sets a budget of 30 minutes for Monday
    When the learner opens the plan on a Monday
    Then the sum of the estimated minutes of the planned tasks is 30 or less

  # VAL_STUDY_PlanAdapts validates REQ_STUDY_AdaptPlanToTime
  Scenario: VAL_STUDY_PlanAdapts
    Given a budget of 30 minutes per day
    And the learner studied 15 active minutes per day for 14 days
    When the planner projects the next 60 days
    Then the projected capacity per day is less than 30 minutes
    And each projected task shows the numbers that produced it

  # VAL_STUDY_ReadOnPhone validates REQ_STUDY_ActiveReading
  Scenario: VAL_STUDY_ReadOnPhone
    Given a unit with text in the active learning path
    When the learner opens the unit on a phone and reads it for 2 minutes
    Then the text fits the screen width
    And a reading row with about 120 seconds is recorded for the unit

  # VAL_STUDY_RecallRecorded validates REQ_STUDY_ActiveRecall
  Scenario: VAL_STUDY_RecallRecorded
    Given a topic that is due
    When the learner finishes the review with recall 60 percent and rating "good"
    Then a cycle event with recall 0.6 and rating "good" is recorded
    And the next due date of the topic is computed from that recall

  # VAL_STUDY_IntervalsGrow validates REQ_STUDY_SpacedRepetition
  Scenario: VAL_STUDY_IntervalsGrow
    Given a new flashcard
    When the learner rates it "good" three times when it is due
    Then each interval is longer than the one before

  # VAL_STUDY_TestGradedAtOnce validates REQ_STUDY_PracticeTests, REQ_STUDY_StudyWithoutLLM
  Scenario: VAL_STUDY_TestGradedAtOnce
    Given a practice test with mcq, cloze and free_recall items
    When the learner submits the answers
    Then every answer has a score or a self-rating before the result page opens
    And no network request leaves the computer

  # VAL_STUDY_ProgressSeries validates REQ_STUDY_TrackProgress, REQ_STUDY_TraceableNumbers
  Scenario: VAL_STUDY_ProgressSeries
    Given test answers on 3 different weeks
    When the learner opens the progress of a source
    Then the screen shows the score per week
    And each score equals right answers divided by answers in the database

  # VAL_STUDY_PscppUnchanged validates REQ_STUDY_KeepExistingData
  Scenario: VAL_STUDY_PscppUnchanged
    Given a copy of the PSCPP database before a migration
    When the migration runs
    Then a backup that passes the integrity check exists
    And the PSCPP screens show the same counts, scores and agenda as before

  # VAL_STUDY_DataStaysLocal validates REQ_STUDY_PrivateLocalData
  Scenario: VAL_STUDY_DataStaysLocal
    Given the platform runs
    Then the server listens on 127.0.0.1 only
    And the database, corpus and recordings are files on the local disk

  # VAL_STUDY_RecordAndTranscribe validates REQ_STUDY_OwnRecordings
  Scenario: VAL_STUDY_RecordAndTranscribe
    Given a learning path with audio enabled and language "es"
    When the learner records 1 minute on a unit
    Then the recording plays in the platform
    And a local transcription in "es" is linked to the unit

Feature: Learning-path author
  # VAL_STUDY_BlueprintDocumented validates REQ_STUDY_BlueprintContract
  Scenario: VAL_STUDY_BlueprintDocumented
    When the author asks for the blueprint schema and the catalog
    Then each blueprint file has a JSON Schema
    And each catalog part lists its options

  # VAL_STUDY_TestPathWithoutCode validates REQ_STUDY_NoPlatformChangeForPath, REQ_STUDY_SetupWithClaude
  Scenario: VAL_STUDY_TestPathWithoutCode
    Given the platform at a fixed commit
    When Claude sets up the Spanish test path only with the setup tools
    Then the learning path is active
    And the platform code at that commit has no change

  # VAL_STUDY_McpSetupOnly validates REQ_STUDY_ClaudeSetupOnly
  Scenario: VAL_STUDY_McpSetupOnly
    When a client lists the MCP tools
    Then every tool belongs to the setup group

  # VAL_STUDY_InvalidBlueprintRefused validates REQ_STUDY_ValidateBeforeUse
  Scenario: VAL_STUDY_InvalidBlueprintRefused
    Given a blueprint with an item that has an unknown kind
    When the author runs path.apply
    Then the database does not change
    And the report names the file, the line and the rule

  # VAL_STUDY_UpdateKeepsHistory validates REQ_STUDY_ExtendPath
  Scenario: VAL_STUDY_UpdateKeepsHistory
    Given an active learning path with attempts on item "q1"
    When the author removes "q1" from the blueprint and applies it
    Then "q1" is retired
    And its attempts are still in the database and in past progress

Feature: Public user and contributor
  # VAL_STUDY_OneCommandStart validates REQ_STUDY_SimpleInstall
  Scenario: VAL_STUDY_OneCommandStart
    Given a clean computer with Python
    When the user installs the requirements and runs one start command
    Then the platform opens with no other service running

  # VAL_STUDY_RepositoryClean validates REQ_STUDY_PublicRepository
  Scenario: VAL_STUDY_RepositoryClean
    When the repository is checked before a public release
    Then the documentation is in English
    And no database, corpus file, recording or course material is tracked by git

  # VAL_STUDY_FeatureOnce validates REQ_STUDY_EasyFeatureAddition
  Scenario: VAL_STUDY_FeatureOnce
    Given a new operation with its input and output models and its tests
    When the contributor registers it
    Then it is available in the CLI and the HTTP API for every learning path
    And its tests pass with no running server
```
