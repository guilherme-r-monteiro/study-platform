# 0006. The platform does not call an LLM

Status: proposed. Date: 2026-12-06.

## Context

Today Claude generates and verifies questions in skills, and the platform only stores and schedules them (`docs/plataforma/ARQUITETURA.md`). Grading of open answers (oral exam) was also designed as a queue that Claude reads on request. Transcription is local and never done by Claude.

## Decision

The platform has no LLM client and no API key. Work that needs an LLM goes through the tool surface:

- item generation: Claude writes draft items with `item.create_batch`; a verification step approves them;
- grading of open answers: attempts wait in `pending_grade`; Claude grades them with `grade.submit` against the linked passages and a fixed rubric;
- explanations of the plan or of performance: Claude reads with the read operations.

## Alternatives

- **Built-in LLM calls.** Automatic, but needs a key, has a cost per call, sends study material to a service, and puts prompts inside the code.
- **Optional built-in calls behind a plugin.** Possible later for a public release; see open question 6 in `docs/architecture/implementation-slices.md`.

## Consequences

- The platform runs offline and costs nothing per use.
- Open answers wait until the learner asks Claude to grade them.
- An optional LLM plugin can be added later without a change to the engine, because it would call the same operations.
