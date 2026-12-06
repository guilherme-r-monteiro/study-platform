# 0008. FSRS for items, review cycles for topics

Status: proposed. Date: 2026-12-06.

Satisfies: `SYS_STUDY_ItemFSRS`, `SYS_STUDY_CycleRecall`, `SYS_STUDY_CycleInterval`, `SYS_STUDY_ImplicitCycle`, `SYS_STUDY_ReviewSession`.

## Context

The platform has two schedulers. FSRS schedules cards (`pscpp/revisao.py`). Review cycles with active recall schedule topics (`pscpp/agenda.py`). A general tool could keep only one.

## Decision

Keep both, with clear roles:

- **FSRS** schedules each item (question, flashcard, cloze, audio clip). It answers "which items are due".
- **Review cycles** schedule each topic as a whole, with free active recall before the review and a recall rating after. They answer "which topic to study today".
- Item reviews and reading feed the topic state (implicit cycles), so study outside the plan moves the topic forward.

## Alternatives

- **FSRS only.** Good for small facts; it does not plan the study of a whole chapter or the free recall of a topic, which the current learner uses every day.
- **Cycles only.** Loses per-item retention, which is the core of vocabulary learning.

## Consequences

- The planner combines both in one day plan, in minutes.
- A learning path with only small facts (vocabulary) can set topics as lessons and rely mostly on FSRS.
