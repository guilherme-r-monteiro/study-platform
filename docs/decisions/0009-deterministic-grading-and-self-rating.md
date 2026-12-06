# 0009. Deterministic grading and self-rating

Status: superseded by [0015](0015-plugin-contracts-and-kit.md). Date: 2026-12-06.

The system requirement ids below are from the earlier draft. They are not in the approved [system requirements](../requirements/system-requirements.md).

Satisfies: `SYS_STUDY_DeterministicGrading`, `SYS_STUDY_PracticeTestRun`.

## Context

With no LLM call in a study session ([0010](0010-optional-later-agent-grade.md)), open answers (explain a topic, translate a sentence, speak an answer) need a grade without a model.

## Decision

- Closed kinds (`mcq`, `true_false`, `ordering`) use exact grading.
- Short text kinds (`cloze`, `typed_answer`, `listening`) use exact or fuzzy grading against accepted strings. The fuzzy threshold is a parameter in `path.toml`.
- Open kinds (`free_recall`, `speaking`) show the reference answer after the learner answers. The learner self-rates 1 to 4. For `speaking`, the local transcription and its similarity to the reference are shown before the rating.
- Self-rated kinds (`flashcard`, `audio_clip`) use the rating directly.

## Alternatives

- **LLM grading in the session.** Excluded by 0010. An optional agent grade can come later ([0010](0010-optional-later-agent-grade.md)).
- **Only closed kinds.** Simple, but loses free recall, which is a strong retrieval practice method.

## Consequences

- Every answer has a grade at once.
- Self-ratings can be generous. Practice tests for progress should use closed or short-text kinds; this is a recommendation in the setup skill.
