# 0010. No LLM call in a study session; an optional agent grade comes later

Status: proposed. Date: 2026-12-06.

Supersedes: [0006](0006-no-llm-in-the-study-loop.md).

Satisfies: `SYS_STUDY_StudyOffline`, `SYS_STUDY_Rubric`, `SYS_STUDY_SelfGradeAtOnce`, `SYS_STUDY_AgentGrade`, `SYS_STUDY_ReviewQueue`.

## Context

Decision 0006 keeps every LLM out of the study loop. The platform has no LLM client, and Claude only sets up learning paths.

Practice subjects need judgment on open work: essays, case analyses, designs and drawings.
A rubric lets the learner grade this work at once. A second grade from the agent adds a view that the learner does not have.
The learner chose to keep the session free of LLM calls and to let the agent add a grade later (gap study, decision 2b).

## Decision

- The platform has no LLM client and no API key. A study session makes no LLM call.
- The learner grades open work with a rubric. The platform stores the self-grade, updates the schedule from it and shows the next item at once.
- The agent can write an agent grade for an input later, through the API, with a level per criterion and a comment. The agent finds these inputs in the review queue.
- The platform stores the agent grade apart from the self-grade and shows both to the learner.
- The schedule uses the self-grade. The agent grade is a record for the learner and the agent.
- Closed and structured item types keep a grade function that runs on the computer of the learner ([0009](0009-deterministic-grading-and-self-rating.md)).
- The agent sets up and updates learning paths through the API, as in 0006.

## Alternatives

- **Rubric self-rating only.** Fully offline and simple. Self-grades are less precise than an expert grade, and the learner gets no second view.
- **A local model grades in the session.** Needs a large model on the computer of the learner, and its grades change when the model changes.
- **The session waits for the agent grade.** Breaks `SYS_STUDY_StudyOffline` and stops a session on the phone.

## Consequences

- Every input has a grade at once, and every session runs while the agent is disconnected.
- An agent grade arrives only when the learner works with the agent. Some inputs never get one.
- The learner can compare the self-grade with the agent grade and calibrate the self-grade over time.
