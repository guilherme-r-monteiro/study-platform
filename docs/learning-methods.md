# Learning methods

Last review: 2026-12-06.
Next review: 2027-06-06.

This document lists the learning methods and strategies that the platform uses, with the evidence for each.
It satisfies `REQ_STUDY_CurrentLearningMethods` through `SYS_STUDY_MethodsDocument`, `SYS_STUDY_MethodsReviewDate` and `SYS_STUDY_MethodsReview` in [requirements/system-requirements.md](requirements/system-requirements.md).
The first version comes from the learning research report of 2026-12-06 (`assistant-learning-sota/report.md`).

## Review procedure

1. On the next review date, search for new meta-analyses, benchmark results and scheduler versions for each method below.
2. Change a method, its evidence or its system requirements where the evidence changed.
3. Set the last review date to the review day and the next review date to six months later.

## Methods

| Method | Evidence level | Evidence source | System requirements |
|---|---|---|---|
| Retrieval practice: recall before the answer is shown | High | https://doi.org/10.1037/a0037559 , https://doi.org/10.1037/bul0000309 | `SYS_STUDY_RecallFirst`, `SYS_STUDY_CardSection`, `SYS_STUDY_ExercisesAndTests`, `SYS_STUDY_AudioRecall` |
| Spaced practice with the FSRS memory model | High | https://doi.org/10.1037/0033-2909.132.3.354 , https://github.com/open-spaced-repetition/srs-benchmark | `SYS_STUDY_ItemFsrs`, `SYS_STUDY_UnitMemoryModel` |
| Desired retention and per-subject FSRS parameters | Engineering practice on a validated model | https://github.com/open-spaced-repetition/fsrs4anki/wiki/The-optimal-retention , https://github.com/open-spaced-repetition/py-fsrs | `SYS_STUDY_DesiredRetention`, `SYS_STUDY_SubjectParameters`, `SYS_STUDY_GradedRating` |
| Review gap limited by the time to the deadline | High | https://doi.org/10.1111/j.1467-9280.2008.02209.x | `SYS_STUDY_DeadlineCap` |
| Successive relearning to a criterion after an error | High | https://doi.org/10.1177/09637214221100484 , https://doi.org/10.1037/a0025498 | `SYS_STUDY_RelearningCriterion` |
| Feedback with the correct answer and the source | High | https://doi.org/10.3389/fpsyg.2019.03087 | `SYS_STUDY_AnswerFeedback` |
| Interleaving of confusable topics | Moderate | https://pubmed.ncbi.nlm.nih.gov/31556629/ , https://doi.org/10.1037/edu0000367 | `SYS_STUDY_ConfusableInterleave` |
| Pretest before new content | Moderate | https://doi.org/10.1007/s10648-023-09814-5 | `SYS_STUDY_Pretest` |
| Recall scored against the source, split into idea units | Moderate to high | https://repub.eur.nl/pub/109964/REPUB_109964-OA.pdf | `SYS_STUDY_IdeaUnitRecall` |
| Confidence rating and calibration | Moderate to high | https://doi.org/10.1016/j.learninstruc.2011.08.003 | `SYS_STUDY_ConfidenceRating`, `SYS_STUDY_Calibration` |
| Predicted retention as the mastery measure | Moderate | https://www.justinmath.com/individualized-spaced-repetition-in-hierarchical-knowledge-structures/ | `SYS_STUDY_PredictedRetention` |
| Time budget fit by simulation, load balance and backlog order by retention | Engineering practice on a validated model | https://github.com/open-spaced-repetition/fsrs4anki/wiki/The-optimal-retention , https://newreleases.io/project/github/ankitects/anki/release/24.11 | `SYS_STUDY_RetentionFromBudget`, `SYS_STUDY_NewContentFromCapacity`, `SYS_STUDY_BacklogOrder`, `SYS_STUDY_LoadBalance` |
