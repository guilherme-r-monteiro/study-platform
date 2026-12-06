# 0007. Plan in minutes, adapted by measured time

Status: superseded by [0021](0021-plan-from-measured-time-and-simulation.md). Date: 2026-12-06.

The system requirement ids below are from the earlier draft. They are not in the approved [system requirements](../requirements/system-requirements.md).

Satisfies: `SYS_STUDY_TimeBudget`, `SYS_STUDY_TaskEstimates`, `SYS_STUDY_PlanAdaptation`, `SYS_STUDY_DayPlan`, `SYS_STUDY_LegacyPlanFallback`.

## Context

The learner chooses how much time to spend, and the plan must adapt to the time really spent. The current agenda plans in review cycles per day, from the mean of the last 28 days. Session, reading, review and answer times are already recorded but not used by the plan.

## Decision

- The learner sets a time budget per weekday (`time_budget`).
- Each plan task has an estimate in minutes from the learner's own measured times, with defaults before there is data.
- Two ratios adapt the plan: adherence (studied ÷ budget) for the projection, and estimate correction per task kind (measured ÷ estimated) for the estimates. Both are exponentially weighted with a half-life of 7 days and clipped to a range.
- Today's plan uses the full budget. The projection uses budget × adherence.
- With no budget, the planner gives the current cycles-per-day plan.

## Alternatives

- **Keep cycles per day.** Does not answer "how much time"; topics of very different size count the same.
- **Fixed estimates by content size only.** Does not adapt to the learner.
- **Plan only from measured time, no budget.** The learner loses the choice of how much time to spend.

## Consequences

- The plan shows minutes, a realistic projection and a slack or deficit to the goal date.
- The rules are pure functions with unit tests, and every planned task stores the numbers that produced it.
- PSCPP keeps its current plan until the learner sets a budget.
