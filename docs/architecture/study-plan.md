# Study plan and time budget

The learner chooses a subject and how much time to spend. The planner builds a daily plan in minutes. The planner then adapts to the time that the learner really spends.

## 1. What exists today

- The PSCPP agenda plans in **review cycles per day**, not in minutes (`pscpp/agenda.py`, `capacidade`).
- Capacity is the mean of cycles per day in the last 28 days, or the parameter `capacidade_dia`.
- Measured time exists but the plan does not use it: `sessao_estudo.segundos`, `leitura.segundos`, `card_revisao.segundos`, `resposta.tempo_s`.

The new planner keeps the priority rules and adds a time model.

## 2. Inputs

| Input | Source | Who sets it |
|---|---|---|
| Time budget per weekday (minutes) | `time_budget` | Learner |
| Goal date (optional) | manifest `goal.target_date` | Learner |
| Topics, due dates, priority | learning engine | Computed |
| Due items | `item_schedule` | Computed |
| New content not yet exposed | unit state level below 2 | Computed |
| Measured time | `session`, `reading`, `attempt.seconds` | Measured |

```sql
time_budget(weekday INTEGER CHECK (weekday BETWEEN 0 AND 6), minutes INTEGER NOT NULL, valid_from TEXT NOT NULL,
            PRIMARY KEY (weekday, valid_from))
plan_snapshot(computed_at TEXT, day TEXT, ordinal INTEGER, task_kind TEXT, ref TEXT, estimated_minutes REAL,
              priority REAL, reason_json TEXT)
```

A change of budget adds rows with a new `valid_from`. History is kept, so a past plan can be rebuilt.

## 3. Task kinds and time estimates

The plan is a list of tasks. Each task has an estimate in minutes.

| Task kind | Estimate |
|---|---|
| `cycle` (review of a topic) | Median active minutes of the last 3 cycles of the topic. With fewer than 2 cycles: topic characters ÷ learner reading rate + due items of the topic × median seconds per item |
| `item_review` (due FSRS items) | Due items × median seconds per attempt, per item kind, last 30 days |
| `new_content` (first reading of units) | Unit characters ÷ learner reading rate |
| `practice_test` | Items × median seconds per test item |
| `pending_grade` | Zero for the learner; Claude does it |

The learner reading rate is the median characters per minute of counted `reading` rows in the last 30 days. Before there is data, the parameter `default_reading_cpm` applies.

## 4. Adaptation to measured time

Two ratios adapt the plan. Both are exponentially weighted means with a half-life of 7 days (parameter `adapt_half_life_days`).

| Ratio | Formula | Effect |
|---|---|---|
| Adherence `a` | active minutes studied ÷ budget minutes, per day | Projected capacity of a future day = budget × `a` |
| Estimate correction `c[k]` | measured minutes ÷ estimated minutes, per task kind `k` | Future estimates of kind `k` are multiplied by `c[k]` |

Both ratios are clipped to a range (parameters `adherence_min`, `adherence_max`, `correction_min`, `correction_max`) so that one bad day does not break the plan.

Rules:

1. **Today's plan uses the full budget.** It respects what the learner chose.
2. **The projection uses budget × adherence.** It shows what will really happen at the current pace.
3. **Feasibility.** With a goal date, the planner compares the minutes needed (all new content once, plus the review load to keep due items and cycles current) with the projected capacity to the goal date. The result is a number of minutes of slack or deficit. The screen shows the number only. Claude explains it when the learner asks.
4. **No budget set.** The planner falls back to the current rule: cycles per day from the last 28 days. The existing PSCPP plan does not change until the learner sets a budget.

## 5. Filling one day

```mermaid
flowchart TB
    start[Day budget in minutes] --> due[Due item reviews, up to the review share]
    due --> cycles[Due topic cycles by priority]
    cycles --> fresh[New content by weight]
    fresh --> rest{Minutes left?}
    rest -- yes --> more[Next items not yet due by priority]
    rest -- no --> done[Day plan]
    more --> done
```

- Topic priority is the current rule: weight × need × risk (`pscpp/agenda.py` rule 4).
- The fill is greedy by priority per minute. A task that does not fit is not split, except `item_review` and `new_content`, which split at item or unit level.
- `review_share_max` (default 0.5) limits review time, so that new content always moves forward. `new_content_min` (default 0.2) reserves a minimum share for new content while there is new content.
- Each planned task stores the numbers that produced it in `reason_json`.

## 6. Measuring session time

- A session starts when the learner starts a task and ends on "finish" or after `idle_timeout_s` (default 300) with no activity.
- The client sends a heartbeat every 30 seconds only while the page is visible (Page Visibility API). Active seconds are the sum of the intervals between heartbeats that are shorter than the idle timeout.
- The session stores `planned_minutes` when it starts from a plan task. Then the estimate correction can compare plan and reality per task.
- Time outside the platform (paper book, phone audio outside the app) can be added by hand as a session with kind `manual`. It counts for adherence but not for estimate correction.

## 7. Example: Spanish with 30 minutes on weekdays

1. The learner sets 30 minutes Monday to Friday and 60 minutes on Saturday.
2. Week 1: no data. The planner uses `default_reading_cpm` and 20 seconds per flashcard. Day plan: 10 minutes of due flashcards, 20 minutes of a new lesson.
3. The learner studies 18 minutes on average. Adherence goes to about 0.6. The projection shows that lesson 12 moves from week 6 to week 9.
4. Flashcards take 12 seconds each, not 20. The correction for `item_review` goes to 0.6, and the next plans fit more cards in the same time.
