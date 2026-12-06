# 0020. FSRS for items and for leaf units, with idea-unit recall

Status: proposed. Date: 2026-12-06.

Supersedes: [0008](0008-fsrs-for-items-and-cycles-for-topics.md).

Satisfies: `SYS_STUDY_ItemFsrs`, `SYS_STUDY_UnitMemoryModel`, `SYS_STUDY_IdeaUnitRecall`, `SYS_STUDY_DesiredRetention`, `SYS_STUDY_SubjectParameters`, `SYS_STUDY_GradedRating`, `SYS_STUDY_DeadlineCap`.

## Context

Decision 0008 kept FSRS for items and hand-made review cycles for topics.
The learning research found no evidence for the fixed interval scale of the cycles, and a weak signal in a self-rated recall percentage.
The approved requirements ask for an FSRS state per leaf unit, scored by idea units.

## Decision

- FSRS-6 (the installed `fsrs` library) schedules each item and each leaf unit.
- A unit recall is scored by the idea units that the learner marks; the share maps to a rating with configured thresholds.
- Graded items give 1 for wrong and 3 for correct; partial scores map with the thresholds of the item type. Response time does not change the rating.
- Desired retention is per path, 0.90 by default. Parameters are fitted per subject after the minimum review count, with the optimizer of the FSRS library where it is installed.
- No interval goes past a deadline.

## Alternatives

- **Topic cycles with the fixed scale (0008).** No evidence for the scale; two schedulers to tune.
- **Bayesian knowledge tracing per skill.** Good for skill mastery, but it needs skill labels per item and does not schedule reviews.

## Consequences

- One memory model for items and units. The planner simulates both with the same code.
- The existing subject keeps its current agenda until the learner asks for the FSRS unit recall. Then it seeds its unit states from its cycle history ([migration.md](../architecture/migration.md), [decision 0004](0004-evolve-in-place-with-views.md)).
- The optimizer needs PyTorch, which installs only when a subject needs it ([decision 0024](0024-large-packages-on-demand.md)). Without it, the default parameters stay.
