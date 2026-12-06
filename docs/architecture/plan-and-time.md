# Plan and time

The learner gives a time target. The platform measures the real study time and builds the roadmap of the next days for the time that the learner really has.
When the learner studies less than the target, the platform changes the plan. Without a deadline, it shows no message that the learner is behind.

Satisfies: `SYS_STUDY_TimeTarget`, `SYS_STUDY_ActiveTime`, `SYS_STUDY_TimeDetails`, `SYS_STUDY_TaskEstimates`, `SYS_STUDY_RoadmapFit`, `SYS_STUDY_RetentionFromBudget`, `SYS_STUDY_NewContentFromCapacity`, `SYS_STUDY_BacklogOrder`, `SYS_STUDY_LoadBalance`, `SYS_STUDY_DeadlineNeed`, `SYS_STUDY_DeadlineAlert`, `SYS_STUDY_RoadmapView`, `SYS_STUDY_PredictedRetention`, `SYS_STUDY_ProgressSeries`, `SYS_STUDY_ProgressFromRecords`, `SYS_STUDY_MetricSeries`.
Components: `CMP_TimeTracker`, `CMP_Planner`, `CMP_Progress`.
Decision: [0021](../decisions/0021-plan-from-measured-time-and-simulation.md).

## 1. Overview

```mermaid
flowchart TB
    target[Time target: minutes per weekday] --> avail[Available minutes per day]
    actual[Active time: 14-day mean] --> avail
    avail --> sim[Workload simulation over the FSRS states]
    sim --> ret[Desired retention: highest value that fits]
    sim --> newc[New items and new units per day]
    ret --> days[Day fill: due work, then new work, balanced over the fuzz range]
    newc --> days
    est[Task estimates from measured times] --> days
    days --> roadmap[Roadmap of the next days]
    deadline[Deadline, if any] --> need[Daily minutes needed]
    need --> alert[Warning when actual time is less than the need]
```

## 2. Time

| Part | Rule | Requirement |
|---|---|---|
| Target | Minutes per weekday, with the date from which it is valid. A change adds rows; old rows stay | `SYS_STUDY_TimeTarget` |
| Active time | The page sends a heartbeat each 30 s while it is visible and the learner acts (input, scroll, playback, frame `activity` messages). Active seconds are the sum of the gaps between heartbeats that are shorter than the idle time, 120 s by default | `SYS_STUDY_ActiveTime` |
| Playback | Audio or video playback counts as activity while it plays, so listening on the phone counts | `SYS_STUDY_ActiveTime` |
| Details | Per day of a chosen period: target and actual minutes | `SYS_STUDY_TimeDetails` |

## 3. Task estimates

| Task | Estimate | Default before data |
|---|---|---|
| Item review | Median seconds per input of the item type, last 30 days | 20 s |
| Unit recall | Median minutes of the last 3 recalls of units of similar size | 5 min |
| New unit | Unit words ÷ reading rate of the learner, or unit duration for audio and video | 200 words per minute |
| New items of a unit | New items × median seconds of first inputs | 40 s per item |
| Practice task | Median minutes of the last 3 sessions of the task | The minutes in the task |

Estimates are medians of measured rows, so they trace to records (`SYS_STUDY_TaskEstimates`).

## 4. Available time and the roadmap

1. **Available minutes.** For each future day: the target of that weekday. When the mean active time of the last 14 days is less than the mean target, the available minutes are scaled to that mean (`SYS_STUDY_RoadmapFit`).
2. **Simulation.** A pure function simulates the next 60 days of reviews from the FSRS states, the parameters of the subject and the task estimates. It is a day-by-day expected-value simulation, not a random one, so the same records give the same plan.
3. **Retention.** The planner runs the simulation for each retention from 0.80 to 0.95 in steps of 0.01. It keeps the highest retention whose mean daily review minutes fit in the available minutes minus the minutes for new work. It also reports the extra minutes per day of the next higher value (`SYS_STUDY_RetentionFromBudget`). A retention that the learner sets by hand wins.
4. **New work.** The number of new items and new units per day is the largest that keeps the simulated review minutes of the next 30 days in the available minutes (`SYS_STUDY_NewContentFromCapacity`).
5. **Backlog.** When due work needs more minutes than the day has, it is ordered from the lowest predicted retention to the highest. The rest moves to the next day (`SYS_STUDY_BacklogOrder`).
6. **Load balance.** Each new due date is placed on the day in the FSRS fuzz range with the lowest planned minutes relative to the available minutes of that day (`SYS_STUDY_LoadBalance`).
7. **Roadmap.** The roadmap lists, for each of the next 14 days, the tasks, their units and the planned minutes (`SYS_STUDY_RoadmapView`). Each planned task stores the numbers that produced it.

## 5. Deadline

| Part | Rule | Requirement |
|---|---|---|
| Need | Daily minutes to finish the remaining new units and items before the deadline, plus the simulated review minutes of that period, at the desired retention, divided by the days left | `SYS_STUDY_DeadlineNeed` |
| Warning | When the 14-day mean active time is less than the need, the Plan section shows a warning with the daily minutes needed | `SYS_STUDY_DeadlineAlert` |
| Intervals | No interval goes past the deadline | `SYS_STUDY_DeadlineCap` |
| Retention at the deadline | From the FSRS states, projected to the deadline date with no more reviews after today's plan | `SYS_STUDY_PredictedRetention` |

## 6. Progress values

| Value | Rule | Requirement |
|---|---|---|
| Score per week | Correct ÷ answered of `test` inputs, per week, per part of the path (unit, parent unit, path) | `SYS_STUDY_ProgressSeries` |
| Predicted retention | Mean FSRS retrievability of the items of a part, today and at the deadline | `SYS_STUDY_PredictedRetention` |
| Metric series | Each metric of a practice task per session, with its target line | `SYS_STUDY_MetricSeries` |
| Source of values | Each value is a query over stored inputs and schedules. No value is typed by hand | `SYS_STUDY_ProgressFromRecords` |

## 7. Reuse from the existing installation

| Existing part | Use | Change |
|---|---|---|
| `pscpp/agenda.py`: priority and the 60-day projection | Day fill and roadmap | Minutes instead of cycles per day; FSRS unit states instead of the hand-made interval scale |
| `sessao_estudo` and heartbeat timing in the web interface | Active time | Idle time and playback rule |
| `pscpp/desempenho.py`: drill-down by source | Score per week by part | The part tree comes from the path units |
| `scripts/dominio.py`: recency-weighted mastery | Not kept as a default | Predicted retention replaces it; a subject can keep it as a view |
