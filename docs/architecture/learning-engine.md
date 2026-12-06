# Learning engine

The learning engine is shared by all learning paths. It contains no path-specific rule. A learning path changes the engine only through parameters (`param` table, set from `path.toml`) and catalog parts that its blueprint enables. The engine runs with no LLM.

The engine has five parts.

```mermaid
flowchart TB
    reading[Active reading] --> activity[Activity log]
    recall[Active recall on review cycles] --> activity
    items[Item review: FSRS] --> activity
    tests[Practice tests] --> activity
    activity --> state[Unit and topic state]
    state --> history[Performance history]
    state --> planner[Study planner]
```

## 1. Item scheduling (FSRS)

- Every item that enters review gets a row in `item_schedule` with the FSRS state.
- The library is `fsrs` (already used, version 6.3.4 in `requirements.txt`).
- A self-rated kind (`flashcard`, `free_recall`, `audio_clip`) records the rating 1 to 4 directly. For `free_recall`, the learner rates after the reference answer is shown.
- A graded kind (`mcq`, `cloze`, `typed_answer`, `listening`) maps the score and the time to a rating: wrong is 1; right and slow is 2; right is 3; right and fast is 4. The thresholds are parameters.
- A review session mixes item kinds and origins. Priority order: due by FSRS (most overdue first), then wrong last time (an unexpected error first), then new. Items not due only fill an incomplete session. This is the current R5 rule (`pscpp/revisao.py`).

## 2. Review cycles with active recall

A topic is reviewed as a whole in a **review cycle** (the current "giro").

1. The learner opens the topic.
2. Before the review, the learner writes or says what they remember (active recall).
3. The learner reviews the units and the items of the topic.
4. At the end, the learner rates the recall (20 to 100 percent) and the difficulty (hard, good, easy).
5. The engine records a `cycle_event` and computes the next interval.

The interval rule is the current one (`pscpp/agenda.py`), with names made generic:

- interval = review scale (days for cycle n) × factor, at least 1 day, at most a fraction of the days to the goal date;
- factor = recall weight × recall factor × rating factor + (1 − recall weight) × score factor;
- a cycle without recall (imported history) uses only the score factor.

**Implicit cycles.** Study outside the plan counts. When reading, recording or item reviews cover at least `exposure_cycle` (default 60 percent) of the topic's characters since the last cycle, the engine records an implicit cycle without recall. This is the current `giros_implicitos` rule (`pscpp/atividade.py`).

Optional modifiers are catalog parts, not engine rules. A blueprint enables them by name. Example: the PSCPP class-difficulty model (Rasch, `pscpp/dificuldade.py`) multiplies the interval and splits the priority into "hard for all" and "gap". A learning path without class data does not load it.

## 3. Active reading

Active reading is reading with evidence of engagement.

| Signal | How it is measured | Use |
|---|---|---|
| Reading time per unit | The reader sends visible seconds per unit (`reading`) | Exposure; time per character for the planner |
| Reading speed guard | Seconds below `chars / reading_cps_max` do not count | Stops a fast scroll from counting as reading |
| Recall prompt at unit end | Optional: one cloze or one question from the unit | Converts reading into retrieval practice |
| Read-aloud recording | Recording on top of a unit (current "Gravar") | Exposure; later audio clips |
| Annotations | Learner notes per passage (planned, not built today) | Personal notes; a source for learner items |

When the blueprint has a glossary, the reader also offers: tap a term to see the glossary entry, and add the term as a learner flashcard. That is a catalog part (`word_lookup`), not an engine feature.

## 4. Practice tests

A practice test is a fixed list of items answered in test conditions.

- Origins stay separate: course tests and setup tests have different ids and different filters.
- Answers in a test have context `test`. Only these count for performance.
- Grading is by item kind and is deterministic (rules in [learning-path-blueprint.md](learning-path-blueprint.md) §2). `free_recall` and `speaking` show the reference answer and ask the learner for a self-rating. No answer waits for an LLM.
- A disputed item leaves all calculations until the learner restores it. The learner can correct the answer key of a `learner` item in the platform. A `course` or `setup` item is corrected in the blueprint, at the next setup update.

## 5. Performance history

Performance is a time series per node of a tree.

- Trees: by source (source → unit) and by outline (outline node → unit). PSCPP uses both (`pscpp/desempenho.py`).
- Each node shows: score (right ÷ answered), score of the last 15, count, weight, and a series by test or by week.
- Weight of a node = share of course items in that node, with a recency half-life (`peso_meia_vida_simulados` today). A learning path without course items uses the outline weight or equal weight.
- Mastery per topic = recency-weighted score, shrunk to the parent level with a prior strength K (current `scripts/dominio.py`: half-life 40 tests, K = 4).
- Every value comes from rows. No hidden weights. The screen shows only percentages and counts.

## 6. Unit state

Unit state is derived from activity and is never stored as typed input.

| Level | Meaning |
|---|---|
| 0 | Not in the platform |
| 1 | Text in the platform |
| 2 | Exposed: read with time, recorded, or heard in a transcript |
| 3 | Retained: items of the unit are reviewed and not overdue, with a score above a parameter |

This generalizes the PSCPP maturity matrix (`pscpp/matriz.py`, `docs/plataforma/ROADMAP_maturidade.md`).
