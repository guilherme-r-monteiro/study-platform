# S02B: Grade library and score-to-rating map

Wave 3. Model class: low-budget implementer (pure functions with fixture tables). Size: M. Slice: 2.

## 1. Goal

Write the grade recipes of the grade library as pure functions, the state check recipes for tools, and the map from a score to an FSRS rating.
Connect them to the kit, so that the check groups `grade` and `checks` of `organon plugin check` change from `skipped` to real results.

- System requirements delivered: `SYS_STUDY_PartialScore` (score 0 to 1 and the map with the thresholds of the item type).
- It prepares `SYS_STUDY_GradedRating`, `SYS_STUDY_Rubric`, `SYS_STUDY_StepItems`, `SYS_STUDY_ParsonsItem`, `SYS_STUDY_ImageRegionItem`, `SYS_STUDY_TestFeedback`, `SYS_STUDY_StateCheck`, which later steps deliver.
- Acceptance scenarios moved forward: `VAL_STUDY_PracticeWithFeedback` (grade part).

## 2. Depends on

| Step | What it gives |
|---|---|
| S02A | `grade-result.schema.json`, the kit check registry, the `grade.fixtures_match` and `checks.fixtures_match` check ids, the item-type and tool templates |

## 3. Architecture slice

Component: `CMP_GradeService` (the pure part). Read first: [plugin-architecture.md §4.1 and §4.2](../../architecture/plugin-architecture.md), [learning-engine.md §2 and §4](../../architecture/learning-engine.md), the ledger row "Grade library" in [README §8.1](../README.md#81-interface-ledger).

### 3.1 Public interface

| Module | Interface |
|---|---|
| `organon/engine/grade/model.py` | `Recipe` (`StrEnum`): `exact`, `choice`, `set`, `text`, `order`, `regions`, `tests`, `checks`, `steps`, `rubric`, `self`. `GradeResult(score: float, feedback: str, steps: list[StepScore] or None, criteria: list[CriterionLevel] or None)` (frozen Pydantic model; `score` in 0 to 1). `StepScore(step: int, score: float)`. `CriterionLevel(criterion: str, level: str, points: float, max_points: float)` |
| `organon/engine/grade/recipes.py` | `grade(recipe: Recipe, params: dict, body: dict, answer: dict, given: dict) -> GradeResult`. Raises `GradeInputError(field, message)` on a `given` that does not fit the recipe |
| `organon/engine/grade/rating.py` | `score_to_rating(score: float, fail_below: float = 0.5, pass_at: float = 1.0) -> Literal[1, 2, 3]`. Raises `ValueError` when `score` is outside 0 to 1, or unless `0 <= fail_below < pass_at <= 1` |
| `organon/engine/grade/state_checks.py` | `StateCheck` (`StrEnum`): `state_field_range`, `state_field_equals`, `state_count_where`. `run_state_check(check: StateCheck, params: dict, state: dict) -> bool` |

`numeric` and `symbolic` are not in this step. S14A adds them with Pint and SymPy.

### 3.2 Recipe rules

All rules are exact. "Normalize" means: Unicode NFC, `casefold()`, white space folded to one space, trimmed; and, when `params.ignore_accents` is true (default true), each combining mark removed after NFD.

| Recipe | `answer` | `given` | Score | Feedback |
|---|---|---|---|---|
| `exact` | `{"value": any JSON}` | `{"value": any JSON}` | 1 when the two values are equal as JSON, else 0 | `Correct.` or `The correct answer is: <value>` |
| `choice` | `{"correct": [index]}` | `{"selected": [index]}` | With one correct index: 1 when `selected == correct`, else 0. With more: `max(0, (hits − wrong picks) / len(correct))` | `Correct.` or `Correct options: <1-based list>` |
| `set` | `{"values": [str]}` | `{"values": [str]}` | `|A ∩ G| / |A ∪ G|` after normalize; 1 when both are empty | `Missing: <list>. Not expected: <list>.` (empty parts left out) or `Correct.` |
| `text` | `{"accepted": [str]}` | `{"text": str}` | 1 when the normalized text equals a normalized accepted string. Else, when `params.similarity` (0 to 1) is set and the best `difflib.SequenceMatcher(None, a, b).ratio()` is at or above it: 1. Else 0 | `Correct.` or `Accepted answer: <first accepted>` |
| `order` | `{"lines": [{"id": str, "indent": int}]}` | `{"lines": [{"id": str, "indent": int}]}` | `L / max(len(answer.lines), len(given.lines))`, where `L` is the length of the longest common subsequence of the two lists, two lines being equal when the id and the indent are equal | `<L> of <n> lines in place.` |
| `regions` | `{"regions": [{"label": str, "box": [x0, y0, x1, y1]}]}` (coordinates 0 to 1) | `{"marks": [{"label": str, "point": [x, y]}]}` | `matched / max(len(regions), len(marks))`; a region is matched when a mark with the same normalized label is inside its box (edges included); one mark matches at most one region | `<matched> of <n> regions correct.` |
| `tests` | `{"tests": [{"name", "hidden"}]}` | `{"result": <code-runner result>}` | passed tests ÷ tests in `answer.tests`; a test missing from the result counts as failed; `timed_out` or `memory_exceeded` gives 0 | `<p> of <n> tests passed.` and one line per failed visible test with its message; hidden tests only as a count |
| `checks` | `{"checks": [{"check": str, ...params}]}` | `{"results": [{"check": str, "passed": bool, "message": str}]}` | passed ÷ checks in `answer.checks` | One line per check: `✓` or `✗`, the check name, the message |
| `steps` | `{"steps": [{"weight": number > 0, "recipe": Recipe, "params": {}, "answer": {}}]}` | `{"steps": [given per step]}` | Weighted mean of the step scores; a missing step scores 0; `steps` lists each `StepScore` | `Step <k>: <feedback of step>` per step |
| `rubric` | `{"criteria": [{"id", "weight": number > 0, "levels": [{"level": str, "points": number >= 0}]}]}` | `{"levels": {"<criterion id>": "<level>"}}` | `Σ weight × points ÷ max points of the criterion` ÷ `Σ weight`; a missing criterion gives 0 for it; `criteria` lists each `CriterionLevel` | `<criterion>: <level>` per criterion |
| `self` | `{}` (the reference is in the body or the answer of the item type) | `{"rating": 1 to 4}` | `(rating − 1) / 3` | empty |

For a self-rated item type, the grade service (S07B) uses the rating of the learner directly as the FSRS rating, not `score_to_rating`. This step documents that rule in `plugin-kit/contracts/item-type.md`.

`score_to_rating`: `score < fail_below` gives 1; `fail_below <= score < pass_at` gives 2; `score >= pass_at` gives 3.

### 3.3 State check rules

| Check | `params` | True when |
|---|---|---|
| `state_field_range` | `{"path": "a.b[0].c", "min": number, "max": number}` | The value at the path is a number and `min <= value <= max` |
| `state_field_equals` | `{"path", "value"}` | The value at the path equals `value` as JSON |
| `state_count_where` | `{"path": "<list path>", "field", "value", "min", "max"}` | The count of list elements whose `field` equals `value` is in `min` to `max` |

A path that does not exist gives false.

### 3.4 Kit connection

- `organon/kit/checks/grade.py`: for each `fixtures/grade/*.json` of an item type whose manifest has `kind_fields.grade.recipe`, run `grade(...)` and compare: `abs(score − expected_score) <= 0.001`; when `expected_feedback` is set, it must be a substring of the feedback. Item types with `kind_fields.grade.worker` call the worker method `grade` through `WorkerProcess`.
- `organon/kit/checks/checks.py`: for each `fixtures/checks/*.json` of a tool, run the check by its `kind_fields.checks.<name>.recipe` and `params`, or through the worker method `check` when the check names `worker`.

### 3.5 Must not change

`plugin-kit/contracts/*.schema.json` (only the Markdown contract documents get the rules of §3.2), `organon/kit/checks/package.py`, `organon/kit/checks/schemas.py`, `organon/api/`, `pscpp/`, `testes/`, `tools/verify/`, `tests/fixtures/corpus/`.

## 4. Frameworks and libraries

Python 3.12 standard library only (`difflib`, `unicodedata`), pydantic 2.14.4.

## 5. Files to create or change

```text
organon/engine/__init__.py
organon/engine/grade/__init__.py  model.py  recipes.py  rating.py  state_checks.py
organon/kit/checks/grade.py  organon/kit/checks/checks.py
plugin-kit/contracts/item-type.md  plugin-kit/contracts/tool.md   recipe and check tables
tests/unit/grade/fixtures/<recipe>.json      one file per recipe: [{"params", "body", "answer", "given", "score", "feedback_contains"}]
tests/unit/grade/test_recipes.py  test_rating.py  test_state_checks.py
tests/integration/test_kit_grade_groups.py
```

## 6. Tests to write first

| Test | Proves |
|---|---|
| `test_recipes.py::test_fixture_table[<recipe>-<case>]` | Each case of each fixture file gives its score within 0.001 and its feedback text (parametrized; at least 4 cases per recipe, one of them a partial score where the recipe allows it) |
| `test_recipes.py::test_text_ignores_accents_by_default` | `"Mancha"` matches `"mánchá "` |
| `test_recipes.py::test_tests_recipe_hides_hidden_messages` | A failed hidden test adds no message to the feedback |
| `test_recipes.py::test_rubric_weights` | Weights 2 and 1 with levels at full and half points give 0.8333 |
| `test_recipes.py::test_given_of_wrong_shape_raises` | `choice` with `{"text": "a"}` raises `GradeInputError` with the field `selected` |
| `test_rating.py::test_thresholds` | 0.49 → 1, 0.5 → 2, 0.99 → 2, 1.0 → 3 with the defaults; 0.7 → 3 with `pass_at = 0.7` |
| `test_rating.py::test_invalid_thresholds_raise` | `fail_below = pass_at` raises `ValueError` |
| `test_state_checks.py::test_missing_path_is_false` | A path to a missing key gives false |
| `test_kit_grade_groups.py::test_templates_report_grade_and_checks_passed` | The item-type template reports `grade.fixtures_match` passed; the tool template reports `checks.fixtures_match` passed |

## 7. VALs

Setup: [protocol §3](../verification-protocol.md#3-setup-from-a-clean-clone) with `STEP=S02B`. No server.

```gherkin
Scenario: VAL_DEV_S02B_1 A partial score maps to the rating with the thresholds of the item type
  # covers: SYS_STUDY_PartialScore
  Given the score-to-rating map
  When the verifier maps fixed scores with the default and with custom thresholds
  Then each rating is the stated one
```

```bash
run_val.sh VAL_DEV_S02B_1 -- python - <<'PY'
from organon.engine.grade.rating import score_to_rating as r
cases = [((0.0,), 1), ((0.49,), 1), ((0.5,), 2), ((0.75,), 2), ((0.999,), 2), ((1.0,), 3),
         ((0.6, 0.3, 0.6), 3), ((0.29, 0.3, 0.6), 1), ((0.3, 0.3, 0.6), 2)]
for args, want in cases:
    got = r(*args)
    assert got == want, (args, got, want)
for bad in [(1.2,), (-0.1,), (0.5, 0.6, 0.6)]:
    try:
        r(*bad)
    except ValueError:
        continue
    raise AssertionError(bad)
print("ok")
PY
```

Pass condition: exit 0 and the last line of `out.txt` is `ok`.

```gherkin
Scenario: VAL_DEV_S02B_2 Each recipe gives the stated score on verifier cases
  # covers: SYS_STUDY_PartialScore
  Given the grade library
  When the verifier grades its own cases
  Then each score is within 0.001 of the stated value
```

```bash
run_val.sh VAL_DEV_S02B_2 -- python - <<'PY'
from organon.engine.grade.recipes import grade
from organon.engine.grade.model import Recipe as R
C = [
 (R.exact, {}, {}, {"value": 7}, {"value": 7}, 1.0),
 (R.exact, {}, {}, {"value": 7}, {"value": "7"}, 0.0),
 (R.choice, {}, {}, {"correct": [1]}, {"selected": [1]}, 1.0),
 (R.choice, {}, {}, {"correct": [0, 2]}, {"selected": [0, 1]}, 0.0),
 (R.choice, {}, {}, {"correct": [0, 2, 3]}, {"selected": [0, 2]}, 2 / 3),
 (R.set, {}, {}, {"values": ["a", "b"]}, {"values": ["B", "c"]}, 1 / 3),
 (R.text, {}, {}, {"accepted": ["Mancha"]}, {"text": "  mánchá "}, 1.0),
 (R.text, {"ignore_accents": False}, {}, {"accepted": ["Mancha"]}, {"text": "mánchá"}, 0.0),
 (R.text, {"similarity": 0.8}, {}, {"accepted": ["hidalgo"]}, {"text": "hidalgos"}, 1.0),
 (R.order, {}, {}, {"lines": [{"id": "a", "indent": 0}, {"id": "b", "indent": 1}, {"id": "c", "indent": 0}]},
  {"lines": [{"id": "a", "indent": 0}, {"id": "x", "indent": 0}, {"id": "b", "indent": 1}, {"id": "c", "indent": 1}]}, 2 / 4),
 (R.regions, {}, {}, {"regions": [{"label": "A", "box": [0, 0, 0.5, 0.5]}, {"label": "B", "box": [0.5, 0.5, 1, 1]}]},
  {"marks": [{"label": "a", "point": [0.5, 0.5]}, {"label": "B", "point": [0.1, 0.1]}]}, 1 / 2),
 (R.tests, {}, {}, {"tests": [{"name": "t1", "hidden": False}, {"name": "t2", "hidden": True}]},
  {"result": {"tests": [{"name": "t1", "passed": True, "message": ""}, {"name": "t2", "passed": False, "message": "x"}], "stdout": "", "stderr": "", "timed_out": False, "memory_exceeded": False}}, 0.5),
 (R.tests, {}, {}, {"tests": [{"name": "t1", "hidden": False}]},
  {"result": {"tests": [{"name": "t1", "passed": True, "message": ""}], "stdout": "", "stderr": "", "timed_out": True, "memory_exceeded": False}}, 0.0),
 (R.checks, {}, {}, {"checks": [{"check": "a"}, {"check": "b"}]}, {"results": [{"check": "a", "passed": True, "message": ""}, {"check": "b", "passed": False, "message": "low"}]}, 0.5),
 (R.steps, {}, {}, {"steps": [{"weight": 3, "recipe": "exact", "params": {}, "answer": {"value": 1}}, {"weight": 1, "recipe": "exact", "params": {}, "answer": {"value": 2}}]},
  {"steps": [{"value": 1}, {"value": 9}]}, 0.75),
 (R.rubric, {}, {}, {"criteria": [{"id": "c1", "weight": 2, "levels": [{"level": "good", "points": 2}, {"level": "weak", "points": 1}]},
                                  {"id": "c2", "weight": 1, "levels": [{"level": "good", "points": 2}, {"level": "weak", "points": 1}]}]},
  {"levels": {"c1": "good", "c2": "weak"}}, (2 * 1 + 1 * 0.5) / 3),
 (R.self, {}, {}, {}, {"rating": 3}, 2 / 3),
]
for recipe, params, body, answer, given, want in C:
    got = grade(recipe, params, body, answer, given).score
    assert abs(got - want) <= 0.001, (recipe, given, got, want)
res = grade(R.tests, {}, {}, C[11][3], C[11][4])
assert "x" not in res.feedback, res.feedback
print("ok")
PY
```

Pass condition: exit 0 and the last line of `out.txt` is `ok`.

```gherkin
Scenario: VAL_DEV_S02B_3 State checks read fields of a tool state
  # covers: SYS_STUDY_PartialScore
  Given a circuit-like state
  When the verifier runs the three state checks
  Then each result is the stated boolean
```

```bash
run_val.sh VAL_DEV_S02B_3 -- python - <<'PY'
from organon.engine.grade.state_checks import run_state_check as c, StateCheck as S
st = {"parts": [{"type": "led"}, {"type": "resistor"}, {"type": "led"}], "probes": {"d1": {"current": 0.012}}}
assert c(S.state_field_range, {"path": "probes.d1.current", "min": 0.005, "max": 0.02}, st)
assert not c(S.state_field_range, {"path": "probes.d2.current", "min": 0, "max": 1}, st)
assert c(S.state_field_equals, {"path": "parts[1].type", "value": "resistor"}, st)
assert c(S.state_count_where, {"path": "parts", "field": "type", "value": "led", "min": 2, "max": 2}, st)
print("ok")
PY
```

Pass condition: exit 0 and the last line of `out.txt` is `ok`.

```gherkin
Scenario: VAL_DEV_S02B_4 The kit grades fixtures and catches a wrong expected score
  # covers: SYS_STUDY_PartialScore
  Given the item-type template and a copy with one changed expected score
  When the verifier checks both
  Then the template passes grade.fixtures_match and the copy fails it
```

```bash
mkdir -p "$WORK/plugins"
organon plugin new --kind item-type --id g-ok --dest "$WORK/plugins"
cp -r "$WORK/plugins/g-ok" "$WORK/plugins/g-bad"
F=$(ls "$WORK/plugins/g-bad/fixtures/grade/"*.json | head -1); jq '.expected_score = (if .expected_score == 1 then 0 else 1 end)' "$F" > "$WORK/f.json" && mv "$WORK/f.json" "$F"
run_val.sh VAL_DEV_S02B_4.1 -- "organon plugin check $WORK/plugins/g-ok --report $EVIDENCE/g-ok.json > /dev/null && jq -e '.checks[] | select(.id == \"grade.fixtures_match\") | .status == \"passed\"' $EVIDENCE/g-ok.json"
run_val.sh VAL_DEV_S02B_4.2 -- "! organon plugin check $WORK/plugins/g-bad --report $EVIDENCE/g-bad.json > /dev/null; jq -e '.checks[] | select(.id == \"grade.fixtures_match\") | .status == \"failed\"' $EVIDENCE/g-bad.json"
organon plugin new --kind tool --id c-ok --dest "$WORK/plugins"
run_val.sh VAL_DEV_S02B_4.3 -- "organon plugin check $WORK/plugins/c-ok --report $EVIDENCE/c-ok.json > /dev/null && jq -e '.checks[] | select(.id == \"checks.fixtures_match\") | .status == \"passed\"' $EVIDENCE/c-ok.json"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S02B_5 The tests pass
  # covers: SYS_STUDY_PartialScore
  When the verifier runs pytest
  Then no test fails
```

```bash
run_val.sh VAL_DEV_S02B_5 -- "python -m pytest -q tests testes"
```

Pass condition: exit 0.

## 8. Out of scope

- `numeric` and `symbolic` recipes (S14A).
- Storage of grades and the use of the rating by the scheduler (S07A, S07B).
- Worker grade functions beyond the kit call (S02D runs workers in the server).
