# 0021. Plan from the measured time, with retention and new work from a workload simulation

Status: proposed. Date: 2026-12-06.

Supersedes: [0007](0007-plan-in-minutes-with-adaptive-ratios.md).

Satisfies: `SYS_STUDY_TimeTarget`, `SYS_STUDY_ActiveTime`, `SYS_STUDY_TaskEstimates`, `SYS_STUDY_RoadmapFit`, `SYS_STUDY_RetentionFromBudget`, `SYS_STUDY_NewContentFromCapacity`, `SYS_STUDY_BacklogOrder`, `SYS_STUDY_LoadBalance`, `SYS_STUDY_DeadlineNeed`, `SYS_STUDY_DeadlineAlert`.

## Context

Decision 0007 planned in minutes with two adaptive ratios and fixed shares for review and new work.
The learning research found that the fixed shares have no evidence, and that desired retention is the strongest lever on the review workload.
The approved requirements fit the roadmap to the 14-day mean of the actual time.

## Decision

- Available minutes per day come from the target, scaled to the 14-day mean of the active time when that mean is lower.
- A deterministic day-by-day simulation over the FSRS states gives the review minutes for each retention from 0.80 to 0.95. The planner keeps the highest retention that fits, and the largest number of new items and units that keeps the next 30 days in the available minutes.
- Task estimates are medians of measured times, with defaults before data.
- Due work beyond the day is ordered by the lowest predicted retention. New due dates go to the least loaded day in the FSRS fuzz range.
- With a deadline, the planner computes the daily minutes needed and warns when the actual time is less.

## Alternatives

- **Ratios and fixed shares (0007).** Simple, but the shares are constants without evidence, and retention stays fixed.
- **A random (Monte Carlo) simulation.** Closer to reality, but the same records would give different plans.

## Consequences

- The plan explains itself: each task stores the numbers that made it.
- A learner with less time gets a lower retention and fewer new items, and no "behind" message without a deadline.
