# S14A: Numeric and symbolic item types

Wave 5. Model class: low-budget implementer (two plugins on recipes with Pint and SymPy). Size: M. Slice: 14.

## 1. Goal

Add two grade recipes, `numeric` and `symbolic`, to the grade library, and two built-in item types on the item-type contract: `numeric@1` and `symbolic@1`.
A numeric answer is accepted when its value is in the tolerance of the item after conversion to the unit of the item: "2.5 km" is accepted for a reference of 2500 m.
A symbolic answer is accepted when SymPy finds it equivalent to the reference expression: "(x+1)^2" is accepted for "x^2 + 2x + 1".

- System requirements delivered: `SYS_STUDY_NumericAnswer`, `SYS_STUDY_SymbolicAnswer`.
- Acceptance scenarios moved forward: `VAL_STUDY_PracticeWithFeedback` (graded practice items).

This step runs before the session builder (S07B) exists. Its VALs prove the recipes, the plugins, the kit checks and the catalog. The end-to-end run of these items through Today is in the smoke VALs of S17A.

## 2. Depends on

| Step | What it gives |
|---|---|
| S02E | The pattern of a built-in item type plugin (`plugins/builtin/<id>/`), its registration as a core item type, and the S02B grade library with its `Recipe` enumeration and `GradeResult`; through S02D, `get_item_types`; through S02C, the frame host and the kit harness |

## 3. Architecture slice

Components: `CMP_BuiltinItemTypes`, `CMP_GradeService` ([components-and-allocation.md](../../architecture/components-and-allocation.md)).
Read first: [plugin-architecture.md §4.1](../../architecture/plugin-architecture.md#41-item-type), the [README §8.1 interface ledger](../README.md#81-interface-ledger) (grade library, `get_item_types`, frame host), and the files of one S02E plugin, for example `plugins/builtin/typed-answer/`.

### 3.1 Recipes

Add to `organon/engine/grade/recipes.py` (the `Recipe` `StrEnum` gets `NUMERIC = "numeric"` and `SYMBOLIC = "symbolic"`). The code of each recipe is in its own module:

| Module | Function | Rule |
|---|---|---|
| `organon/engine/grade/numeric.py` | `grade_numeric(params, body, answer, given) -> GradeResult` | Parse `given["value"]` (a string such as `"2.5 km"`, `"2,5 km"` or `"2500"`) with one Pint `UnitRegistry` (module constant). A comma between digits is a decimal mark. A value without a unit takes `body["unit"]`. Convert to `answer["unit"]`. Accept when `abs(v - ref) <= abs_tol` or `abs(v - ref) <= rel_tol * abs(ref)`, with `abs_tol` and `rel_tol` from `answer["tolerance"]` (each optional, default 0). Score 1.0 or 0.0 |
| same | feedback | Correct: `"Correct: <value in item unit> <unit>."`. Wrong value: `"Expected <ref> <unit> (±<tolerance>); you gave <v> <unit>."`. A unit of another dimension: score 0.0 and `"The unit <u> cannot convert to <unit>."`. A text that does not parse: score 0.0 and `"The answer is not a number with a unit."` |
| `organon/engine/grade/symbolic.py` | `grade_symbolic(params, body, answer, given) -> GradeResult` | Parse `given["expression"]` and `answer["expression"]` with `sympy.parsing.sympy_parser.parse_expr`, transformations `standard_transformations + implicit_multiplication_application + convert_xor`, with a `local_dict` of the symbols in `body["variables"]` only. Reject a text longer than 500 characters or with `__`, `import`, `lambda`, `eval`. Equivalent when `sympy.simplify(a - b) == 0`, else when `a.equals(b)` is `True`. Score 1.0 or 0.0. The parse and the check run with a 2 s limit (`concurrent.futures` process with `timeout`); a timeout gives score 0.0 and `"The expression is too complex to check."` |
| same | `answer["form"]` (optional) | `"any"` (default) or `"expanded"` or `"factored"`. With `"expanded"`, the given expression must also equal `sympy.expand(given)` structurally; with `"factored"`, it must equal `sympy.factor(given)` |

### 3.2 Item type `numeric@1`

Plugin folder `plugins/builtin/numeric/`. Manifest: `id` `numeric`, `version` `1.0.0`, `kind` `item-type`, `contract` `item-type@1`, `license` `Apache-2.0`, `frame` `frame/index.html`, no `worker`, `needs` `{"devices": [], "services": []}`, `kind_fields` `{"grade": {"recipe": "numeric"}, "thresholds": {"fail_below": 0.5, "pass_at": 1.0}, "self_rated": false}`.

| Schema | Content (JSON Schema 2020-12) |
|---|---|
| Body | `{"prompt": string (Markdown, required), "unit": string (Pint unit, required), "hint"?: string}` |
| Answer | `{"value": number (required), "unit": string (required), "tolerance"?: {"abs"?: number >= 0, "rel"?: number >= 0}}` |
| Input | `{"value": string, 1 to 64 chars (required)}` |

View: the prompt (rendered with the S07C render module when the page provides it in `init`, else as text), one text input with `inputmode="decimal"`, the unit of the body after the input, and a "Submit" button. `get_state` returns `{"value": "<text>"}`. `show_feedback` shows the feedback in place. The input and the button have `data-testid="numeric-input"` and `data-testid="numeric-submit"`.

### 3.3 Item type `symbolic@1`

Plugin folder `plugins/builtin/symbolic/`. Same manifest fields as `numeric`, with `id` `symbolic` and the recipe `symbolic`.

| Schema | Content |
|---|---|
| Body | `{"prompt": string (required), "variables": array of strings matching `^[a-zA-Z][a-zA-Z0-9_]{0,15}$` (required, 1 to 10)}` |
| Answer | `{"expression": string (required), "form"?: "any" or "expanded" or "factored"}` |
| Input | `{"expression": string, 1 to 500 chars (required)}` |

View: the prompt, one text input (`data-testid="symbolic-input"`) with `autocapitalize="off"` and `spellcheck="false"`, a live preview of the parsed expression as KaTeX when the page provides KaTeX in `init` (else no preview), and a "Submit" button (`data-testid="symbolic-submit"`).

### 3.4 Fixtures (both plugins)

`fixtures/grade/*.json` in the kit format of S02A: `{"body", "answer", "input", "expected_score", "expected_feedback_contains"?}`. At least:

| Plugin | Fixture | Expected score |
|---|---|---|
| numeric | `2500 m` given `"2.5 km"` | 1.0 |
| numeric | `2500 m` given `"2,5 km"` | 1.0 |
| numeric | `2500 m` given `"2600 m"`, `abs` 50 | 0.0 |
| numeric | `2500 m` given `"2540 m"`, `abs` 50 | 1.0 |
| numeric | `9.81 m/s**2` given `"9.7 m/s^2"`, `rel` 0.02 | 1.0 |
| numeric | `2500 m` given `"3 kg"` | 0.0, feedback contains `cannot convert` |
| numeric | `2500 m` given `"abc"` | 0.0, feedback contains `not a number` |
| numeric | `20 degC` given `"68 degF"`, `abs` 0.01 | 1.0 |
| symbolic | `x**2 + 2*x + 1` given `"(x+1)^2"` | 1.0 |
| symbolic | `sin(x)**2 + cos(x)**2` given `"1"` | 1.0 |
| symbolic | `x**2 - 1` given `"(x-1)(x+1)"` | 1.0 |
| symbolic | `x**2 - 1` given `"(x-1)^2"` | 0.0 |
| symbolic | `x**2 + 2*x + 1`, form `expanded`, given `"(x+1)^2"` | 0.0 |
| symbolic | given `"__import__('os')"` | 0.0 |

`fixtures/bodies/*.json`: one body per plugin for the frame round trip.

### 3.5 Must not change

The other built-in plugins, the recipes of S02B (only add to the enumeration), `organon/api/`, `organon/store/`, `tools/verify/`, `tests/fixtures/corpus/`, `pscpp/`, `testes/`.

## 4. Frameworks and libraries

pint 0.26.2, sympy 1.14.0 (added to `pyproject.toml` main dependencies). Uses jsonschema 4.26.0 and playwright 1.65.3 through the kit.

## 5. Files to create or change

```text
pyproject.toml                                  add pint, sympy
organon/engine/grade/recipes.py                 add NUMERIC, SYMBOLIC to Recipe and the dispatch
organon/engine/grade/numeric.py
organon/engine/grade/symbolic.py
plugins/builtin/numeric/plugin.json  schemas/{body,answer,input}.schema.json  frame/{index.html,main.js}  fixtures/grade/*.json  fixtures/bodies/*.json  README.md
plugins/builtin/symbolic/  (same layout)
tests/unit/grade/test_numeric.py
tests/unit/grade/test_symbolic.py
tests/integration/test_numeric_symbolic_catalog.py
```

## 6. Tests to write first

| Test | Proves |
|---|---|
| `test_numeric.py::test_converts_km_to_m` | `"2.5 km"` against 2500 m gives 1.0 |
| `test_numeric.py::test_decimal_comma` | `"2,5 km"` gives 1.0 |
| `test_numeric.py::test_absolute_and_relative_tolerance` | Values at the limit pass; values past it fail |
| `test_numeric.py::test_wrong_dimension_gives_typed_feedback` | `"3 kg"` gives 0.0 and `cannot convert` |
| `test_numeric.py::test_offset_units` | `"68 degF"` against `20 degC` gives 1.0 |
| `test_numeric.py::test_value_without_unit_uses_body_unit` | `"2500"` with body unit `m` gives 1.0 |
| `test_symbolic.py::test_equivalent_forms` | The four equivalent fixtures give 1.0 |
| `test_symbolic.py::test_not_equivalent` | `(x-1)^2` against `x**2 - 1` gives 0.0 |
| `test_symbolic.py::test_form_expanded` | A factored answer fails when `form` is `expanded` |
| `test_symbolic.py::test_rejects_unsafe_text` | `__import__('os')` gives 0.0 and no import happens |
| `test_symbolic.py::test_unknown_symbol_fails` | `y + 1` with variables `["x"]` gives 0.0 |
| `test_symbolic.py::test_timeout` | A stubbed slow simplify gives 0.0 and the timeout feedback within 3 s |
| `test_numeric_symbolic_catalog.py::test_core_types_in_catalog` | `get_item_types` for a new path lists `numeric@1` and `symbolic@1` with their schemas and `{"recipe": "numeric"}` and `{"recipe": "symbolic"}` |

## 7. VALs

Setup: [protocol §3](../verification-protocol.md#3-setup-from-a-clean-clone) with `STEP=S14A`, then `serve.sh start`.

```gherkin
Scenario: VAL_DEV_S14A_1 Both plugins pass the offline kit checks
  # covers: SYS_STUDY_NumericAnswer, SYS_STUDY_SymbolicAnswer
  Given the clean clone
  When the verifier runs organon plugin check on each plugin with the network blocked by the kit
  Then every check of the report has the status passed
```

```bash
for p in numeric symbolic; do
  run_val.sh VAL_DEV_S14A_1.$p -- "organon plugin check plugins/builtin/$p > $EVIDENCE/check-$p.json; jq -e '(.checks | length > 0) and (.checks | all(.status == \"passed\")) and ([.checks[] | select(.id | startswith(\"grade\"))] | length >= 7)' $EVIDENCE/check-$p.json"
done
```

Pass condition: both commands exit 0. Each report has at least 7 grade checks (one per fixture of §3.4) and no check with another status than `passed`.

```gherkin
Scenario: VAL_DEV_S14A_2 A broken fixture fails with the named check
  # covers: SYS_STUDY_NumericAnswer
  Given a copy of the numeric plugin with a fixture that expects 1.0 for "3 kg"
  When the verifier runs organon plugin check on the copy
  Then the report has one failed grade check and the command exits with a non-zero code
```

```bash
cp -r plugins/builtin/numeric "$WORK/numeric-broken"
printf '%s' '{"body": {"prompt": "Distance?", "unit": "m"}, "answer": {"value": 2500, "unit": "m"}, "input": {"value": "3 kg"}, "expected_score": 1.0}' > "$WORK/numeric-broken/fixtures/grade/zz-broken.json"
run_val.sh VAL_DEV_S14A_2 -- "! organon plugin check $WORK/numeric-broken > $EVIDENCE/broken.json; jq -e '[.checks[] | select(.status == \"failed\")] | length == 1 and (.[0].id | contains(\"zz-broken\"))' $EVIDENCE/broken.json"
```

Pass condition: exit 0.

```gherkin
Scenario: VAL_DEV_S14A_3 The recipes give the stated scores
  # covers: SYS_STUDY_NumericAnswer, SYS_STUDY_SymbolicAnswer
  Given the grade library
  When the verifier grades the conversion cases and the equivalence cases
  Then each case has the expected score
```

```bash
run_val.sh VAL_DEV_S14A_3 -- python - <<'PY'
from organon.engine.grade.recipes import grade, Recipe
cases = [
 (Recipe.NUMERIC, {"prompt": "d", "unit": "m"}, {"value": 2500, "unit": "m"}, {"value": "2.5 km"}, 1.0),
 (Recipe.NUMERIC, {"prompt": "d", "unit": "m"}, {"value": 2500, "unit": "m", "tolerance": {"abs": 50}}, {"value": "2600 m"}, 0.0),
 (Recipe.NUMERIC, {"prompt": "d", "unit": "m"}, {"value": 2500, "unit": "m"}, {"value": "3 kg"}, 0.0),
 (Recipe.SYMBOLIC, {"prompt": "e", "variables": ["x"]}, {"expression": "x**2 + 2*x + 1"}, {"expression": "(x+1)^2"}, 1.0),
 (Recipe.SYMBOLIC, {"prompt": "e", "variables": ["x"]}, {"expression": "x**2 - 1"}, {"expression": "(x-1)^2"}, 0.0),
]
for recipe, body, answer, given, expected in cases:
    r = grade(recipe, {}, body, answer, given)
    assert abs(r.score - expected) < 0.001, (recipe, given, r.score)
    assert r.feedback
print("ok")
PY
```

Pass condition: exit 0 and the last line of `out.txt` is `ok`.

```gherkin
Scenario: VAL_DEV_S14A_4 The catalog lists both types for each path
  # covers: SYS_STUDY_NumericAnswer, SYS_STUDY_SymbolicAnswer
  Given a subject with a bare path row
  When the agent reads the item types of the path
  Then numeric@1 and symbolic@1 are in the catalog with their schemas and recipes
```

```bash
cat > "$WORK/s14a.json" <<'JSON'
{"steps": [
  {"op": "create_subject", "body": {"title": "Physics", "language": "en"}, "save": {"subject": ".subject_id"}},
  {"op": "_test/create_path_row", "body": {"subject_id": "${subject}", "path_id": "p-phys", "title": "Physics"}},
  {"op": "get_item_types", "body": {"subject_id": "${subject}", "path_id": "p-phys"},
   "expect": "([.item_types[] | select(.type == \"numeric@1\") | .grade.recipe] == [\"numeric\"]) and ([.item_types[] | select(.type == \"symbolic@1\") | .grade.recipe] == [\"symbolic\"]) and ([.item_types[] | select(.type == \"numeric@1\") | .schemas.answer.properties | has(\"tolerance\")] == [true])"}
]}
JSON
run_val.sh VAL_DEV_S14A_4 -- "apiseq.py $WORK/s14a.json --vars $EVIDENCE/vars.json"
```

Pass condition: exit 0.

```gherkin
Scenario: VAL_DEV_S14A_5 The views work at desktop size and on phones
  # covers: SYS_STUDY_NumericAnswer, SYS_STUDY_SymbolicAnswer
  Given the kit harness of S02C with a fixture body of each plugin
  When the verifier enters an answer with touch on each profile
  Then the frame returns the input, the page fits 360 pixels, the targets are 44 pixels and axe has no serious violation
```

```bash
run_val.sh VAL_DEV_S14A_5.1 -- "browse.py --val VAL_DEV_S14A_5 --do 'goto:/_test/harness?dir=$PWD/plugins/builtin/numeric&fixture=fixtures/bodies/distance.json&mode=frame' --do 'frame:iframe' --do 'tap:[data-testid=numeric-input]' --do 'fill:[data-testid=numeric-input]=2.5 km' --do 'tap:[data-testid=numeric-submit]' --do 'frame:main' --do 'expect-text:[data-testid=harness-output]=2.5 km' --do check:fits-width --do check:touch-targets --do check:axe --do check:no-external --do check:console-clean --do shot:numeric"
run_val.sh VAL_DEV_S14A_5.2 -- "browse.py --val VAL_DEV_S14A_5 --do 'goto:/_test/harness?dir=$PWD/plugins/builtin/symbolic&fixture=fixtures/bodies/square.json&mode=frame' --do 'frame:iframe' --do 'tap:[data-testid=symbolic-input]' --do 'fill:[data-testid=symbolic-input]=(x+1)^2' --do 'tap:[data-testid=symbolic-submit]' --do 'frame:main' --do 'expect-text:[data-testid=harness-output]=(x+1)^2' --do check:fits-width --do check:touch-targets --do check:axe --do check:no-external --do check:console-clean --do shot:symbolic"
```

Pass condition: both commands exit 0, on all four profiles, and `$EVIDENCE/VAL_DEV_S14A_5/` has 8 PNG files.

```gherkin
Scenario: VAL_DEV_S14A_6 The unit and integration tests pass
  # covers: SYS_STUDY_NumericAnswer, SYS_STUDY_SymbolicAnswer
  Given the clean clone
  When the verifier runs pytest
  Then no test fails
```

```bash
run_val.sh VAL_DEV_S14A_6 -- "python -m pytest -q tests testes"
```

Pass condition: exit 0.

After the last VAL: `serve.sh stop`.

## 8. Out of scope

- Numeric or symbolic steps inside a `steps@1` item (S14B uses these recipes per step).
- Template variants with parameters (S14C).
- The run of these items in Today sessions (S07D views; the end-to-end smoke is in S17A).
- Units of a subject that Pint does not know: a later subject can add a Pint definition file as subject data.
