# 0006. No LLM in the study loop; Claude sets up learning paths only

Status: superseded by [0010](0010-optional-later-agent-grade.md). Date: 2026-12-06.

Satisfies: `SYS_STUDY_NoLLMClient`, `SYS_STUDY_SetupOnlyMcp`, `SYS_STUDY_DeterministicGrading`.

## Context

The user wants Claude used only to set up new learning paths. The platform must run study sessions, scheduling, recall, tests and progress by itself. Transcription is already local and never done by Claude.

## Decision

- The platform has no LLM client and no API key.
- Claude works only at setup time, through the setup tools ([0002](0002-tool-interface-for-claude.md)): it writes the blueprint, including the item bank, and applies it.
- Every item kind is graded by a deterministic rule or by learner self-rating against a reference answer ([0009](0009-deterministic-grading-and-self-rating.md)).
- No answer waits for an LLM. No plan or progress view needs an LLM explanation.

## Alternatives

- **Claude grades open answers from a queue.** Breaks the "no LLM in the loop" rule and leaves answers without a grade until Claude runs.
- **Built-in LLM calls with the user's own key.** Needs a key, costs money per call, and sends study material to a service.

## Consequences

- The platform runs offline and costs nothing per use.
- Item quality depends on the setup. Disputes exclude bad items at once; a correction goes into the blueprint at the next setup update.
- Generating more items later is a setup update, not a study action.
