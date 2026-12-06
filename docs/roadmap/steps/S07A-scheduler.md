# S07A: Item scheduler: FSRS, retention, rating, deadline cap

Wave 4. Model class: low-budget implementer (thin layer on the fsrs library). Size: M. Slice: 7.

## 1. Goal

Give the platform one pure scheduling function for items and units on FSRS-6: it takes the state, the rating, the time, the desired retention and the deadline, and returns the next state and the due time.
The rating comes from the grade: 1 for wrong, 3 for correct, a partial score through the thresholds of the item type, or the self-rating 1 to 4.
No interval goes past the deadline of the path.

- System requirements delivered: `SYS_STUDY_ItemFsrs`, `SYS_STUDY_DesiredRetention`, `SYS_STUDY_GradedRating`, `SYS_STUDY_DeadlineCap`.
- Acceptance scenarios moved forward: `VAL_STUDY_SpacedReview` (the interval rule).

## 2. Depends on

| Step | What it gives |
|---|---|
| S02B | `organon.engine.grade.rating.score_to_rating(score, fail_below=0.5, pass_at=1.0) -> Literal[1, 2, 3]` |
| S01A | Package, `organon.errors.Invalid` |

This step has no database table and no operation. S07B stores the states; S09B uses the same function for units; S11A simulates with it.

## 3. Architecture slice

Component: `CMP_Scheduler`.
Read first: [learning-engine.md §2 and §3](../../architecture/learning-engine.md), [decision 0020](../../decisions/0020-fsrs-for-items-and-units.md), README [§8.1](../README.md#81-interface-ledger) (Scheduler row).

### 3.1 Module `organon/engine/scheduler.py`

```text
CardState (frozen dataclass)
  fsrs_json: str        output of fsrs.Card.to_dict(), as JSON
  due: datetime         aware
  stability: float | None
  difficulty: float | None
  reps: int
  lapses: int
  last_review: datetime | None

review(card: CardState | None, rating: Literal[1, 2, 3, 4], now: datetime,
       retention: float, deadline: date | None,
       parameters: Sequence[float] | None = None) -> CardState
retrievability(card: CardState, at: datetime, parameters: Sequence[float] | None = None) -> float
interval_days(card: CardState) -> float      (due - last_review) in days
```

Rules:

| Rule | Detail | Requirement |
|---|---|---|
| Library | `fsrs.Scheduler(parameters=..., desired_retention=retention, learning_steps=(), relearning_steps=(), enable_fuzzing=False)` and `Scheduler.review_card(card, Rating(rating), review_datetime=now_utc)`. A `None` card is `fsrs.Card()`. Check the exact 6.3.4 API in its documentation before the code | `SYS_STUDY_ItemFsrs` |
| No learning steps | Learning and relearning steps are empty: each review gives a day-based interval. Relearning inside a session is the job of the session builder (S07B), not of FSRS | `SYS_STUDY_ItemFsrs` |
| No fuzz | Fuzz is off, so the function is deterministic. The load balance of S11A places the due date inside the fuzz range itself | `SYS_STUDY_LoadBalance` (later) |
| Time zone | The fsrs library works in UTC. Convert `now` to UTC for the library and convert `due` back to the offset of `now` | |
| Retention | `retention` must be in [0.80, 0.95]; else `Invalid(code="retention_out_of_range", field="retention")` | `SYS_STUDY_DesiredRetention` |
| Default retention | Callers pass the path value; the path default is 0.90 (S06A) | `SYS_STUDY_DesiredRetention` |
| Parameters | `None` gives the library defaults; S11B passes fitted parameters | |
| Counters | `reps` + 1 on each review; `lapses` + 1 when the rating is 1 and the card was in the review state before | |
| Deadline cap | When `deadline` is given: `days_left = (deadline - now.date()).days`; the cap is `max(days_left, 1)` days; when `due - now` is more than the cap, `due = now + cap` | `SYS_STUDY_DeadlineCap` |

### 3.2 Module `organon/engine/rating_policy.py`

```text
rating_from_grade(score: float | None, self_rating: int | None,
                  fail_below: float, pass_at: float) -> Literal[1, 2, 3, 4]
```

| Input | Rating | Requirement |
|---|---|---|
| `self_rating` given (self-rated types, 1 to 4) | `self_rating` | `SYS_STUDY_ExercisesAndTests` |
| `score` = 0 | 1 | `SYS_STUDY_GradedRating` |
| `score` = 1 | 3 | `SYS_STUDY_GradedRating` |
| other `score` | `score_to_rating(score, fail_below, pass_at)` | `SYS_STUDY_PartialScore` |
| both `None` or both given | `ValueError` | |

Response time never changes the rating.

### 3.3 Must not change

`organon/engine/grade/` (S02B), any table, any operation, `pscpp/revisao.py`, `tools/verify/`, `tests/fixtures/corpus/`.

## 4. Frameworks and libraries

fsrs 6.3.4 (add to the main dependencies). No PyTorch: the optimizer is the `optimizer` extra of S11B ([decision 0024](../../decisions/0024-large-packages-on-demand.md)).

## 5. Files to create or change

```text
pyproject.toml                         fsrs==6.3.4
organon/engine/__init__.py
organon/engine/scheduler.py
organon/engine/rating_policy.py
tests/unit/engine/test_scheduler.py
tests/unit/engine/test_rating_policy.py
```

## 6. Tests to write first

| Test | Proves |
|---|---|
| `test_scheduler.py::test_three_good_reviews_give_growing_intervals` | A new card rated 3 at its due time three times gives intervals i1 < i2 < i3, each at least 1 day |
| `test_scheduler.py::test_again_gives_shorter_interval_and_a_lapse` | After two good reviews, a rating 1 gives an interval shorter than the one before and `lapses == 1` |
| `test_scheduler.py::test_higher_retention_gives_shorter_interval` | The same history at 0.95 gives a shorter last interval than at 0.80 |
| `test_scheduler.py::test_retention_out_of_range_is_rejected` | 0.79 and 0.96 raise `Invalid` with the code `retention_out_of_range` |
| `test_scheduler.py::test_deadline_caps_interval` | With the deadline 5 days after `now`, a card with a 20-day interval gets `due == now + 5 days` |
| `test_scheduler.py::test_deadline_today_gives_one_day` | A deadline equal to today gives `due == now + 1 day` |
| `test_scheduler.py::test_deterministic` | The same inputs give the same `CardState` twice |
| `test_scheduler.py::test_offset_kept` | `now` with offset -03:00 gives `due` with offset -03:00 |
| `test_scheduler.py::test_state_round_trip` | `fsrs_json` loads back into `fsrs.Card` with the same due and stability |
| `test_scheduler.py::test_retrievability_falls_with_time` | Retrievability one day after review is greater than at the due time, and at the due time it is within 0.02 of the retention |
| `test_rating_policy.py::test_table` | Each row of the table in §3.2 |

## 7. VALs

Setup: [protocol §3](../verification-protocol.md#3-setup-from-a-clean-clone) with `STEP=S07A`. No server is needed.

```gherkin
Scenario: VAL_DEV_S07A_1 Three good reviews on their due dates give longer intervals each time
  # covers: SYS_STUDY_ItemFsrs, SYS_STUDY_GradedRating
  Given a new card
  When the card gets the rating "good" (3) on its first day and then on each due date, three times
  Then each interval is longer than the one before, and the first is at least 1 day
```

```bash
run_val.sh VAL_DEV_S07A_1 -- python - <<'PY'
from datetime import datetime, timezone, timedelta
from organon.engine.scheduler import review, interval_days
now = datetime(2026, 12, 7, 8, 0, tzinfo=timezone(timedelta(hours=-3)))
card, intervals = None, []
for _ in range(3):
    card = review(card, 3, now, 0.90, None)
    intervals.append(interval_days(card))
    now = card.due
print(intervals)
assert intervals[0] >= 1 and intervals[0] < intervals[1] < intervals[2], intervals
print("ok")
PY
```

Pass condition: exit 0 and the last line of `out.txt` is `ok`.

```gherkin
Scenario: VAL_DEV_S07A_2 A wrong answer is rating 1, a correct answer is rating 3, a partial score uses the thresholds
  # covers: SYS_STUDY_GradedRating
  Given the rating policy
  When the grade is 0, 1, 0.4, 0.7 and a self-rating 4
  Then the ratings are 1, 3, 1, 2 and 4
```

```bash
run_val.sh VAL_DEV_S07A_2 -- python - <<'PY'
from organon.engine.rating_policy import rating_from_grade as r
got = [r(0.0, None, 0.5, 1.0), r(1.0, None, 0.5, 1.0), r(0.4, None, 0.5, 1.0), r(0.7, None, 0.5, 1.0), r(None, 4, 0.5, 1.0)]
print(got)
assert got == [1, 3, 1, 2, 4], got
print("ok")
PY
```

Pass condition: exit 0 and the last line is `ok`.

```gherkin
Scenario: VAL_DEV_S07A_3 The desired retention changes the interval and stays in its range
  # covers: SYS_STUDY_DesiredRetention
  Given the same history of three good reviews
  When the retention is 0.80 and then 0.95
  Then the last interval at 0.95 is shorter than at 0.80
  And 0.79 and 0.96 are rejected with retention_out_of_range
```

```bash
run_val.sh VAL_DEV_S07A_3 -- python - <<'PY'
from datetime import datetime, timezone
from organon.engine.scheduler import review, interval_days
from organon.errors import OrganonError
def last(ret):
    now, card = datetime(2026, 12, 7, 11, tzinfo=timezone.utc), None
    for _ in range(3):
        card = review(card, 3, now, ret, None); now = card.due
    return interval_days(card)
assert last(0.95) < last(0.80), (last(0.95), last(0.80))
for bad in (0.79, 0.96):
    try:
        review(None, 3, datetime(2026, 12, 7, tzinfo=timezone.utc), bad, None)
        raise SystemExit("accepted %s" % bad)
    except OrganonError as e:
        assert e.code == "retention_out_of_range", e.code
print("ok")
PY
```

Pass condition: exit 0 and the last line is `ok`.

```gherkin
Scenario: VAL_DEV_S07A_4 No interval goes past the deadline
  # covers: SYS_STUDY_DeadlineCap
  Given a card with three good reviews whose next interval is more than 10 days
  When the next review happens 6 days before the deadline
  Then the due date is at most 6 days after the review
  And with the deadline on the review day the due date is 1 day after the review
```

```bash
run_val.sh VAL_DEV_S07A_4 -- python - <<'PY'
from datetime import datetime, timezone, timedelta
from organon.engine.scheduler import review
now, card = datetime(2026, 12, 7, 11, tzinfo=timezone.utc), None
for _ in range(3):
    card = review(card, 3, now, 0.90, None); now = card.due
free = review(card, 3, now, 0.90, None)
assert (free.due - now).days > 10, free.due - now
capped = review(card, 3, now, 0.90, (now + timedelta(days=6)).date())
assert capped.due - now <= timedelta(days=6), capped.due - now
today = review(card, 3, now, 0.90, now.date())
assert today.due - now == timedelta(days=1), today.due - now
print("ok")
PY
```

Pass condition: exit 0 and the last line is `ok`.

```gherkin
Scenario: VAL_DEV_S07A_5 The unit tests pass
  # covers: SYS_STUDY_ItemFsrs, SYS_STUDY_DesiredRetention, SYS_STUDY_GradedRating, SYS_STUDY_DeadlineCap
  When the verifier runs pytest
  Then no test fails
```

```bash
run_val.sh VAL_DEV_S07A_5 -- "python -m pytest -q tests testes"
```

Pass condition: exit 0.

## 8. Out of scope

- Storage of states (`item_schedule` in S07B, `unit_schedule` in S09B).
- Relearning inside a session (S07B).
- Fit of the parameters (S11B), load balance and planner (S11A).
