# 0009. Deterministic grading and self-rating

Status: proposed. Date: 2026-12-06.

Satisfies: `SYS_STUDY_DeterministicGrading`, `SYS_STUDY_PracticeTestRun`.

## Context

With no LLM in the study loop ([0006](0006-no-llm-in-the-study-loop.md)), open answers (explain a topic, translate a sentence, speak an answer) need a grade without a model.

## Decision

- Closed kinds (`mcq`, `true_false`, `ordering`) use exact grading.
- Short text kinds (`cloze`, `typed_answer`, `listening`) use exact or fuzzy grading against accepted strings. The fuzzy threshold is a parameter in `path.toml`.
- Open kinds (`free_recall`, `speaking`) show the reference answer after the learner answers. The learner self-rates 1 to 4. For `speaking`, the local transcription and its similarity to the reference are shown before the rating.
- Self-rated kinds (`flashcard`, `audio_clip`) use the rating directly.

## Alternatives

- **LLM grading.** Excluded by 0006.
- **Only closed kinds.** Simple, but loses free recall, which is a strong retrieval practice method.

## Consequences

- Every answer has a grade at once.
- Self-ratings can be generous. Practice tests for progress should use closed or short-text kinds; this is a recommendation in the setup skill.
