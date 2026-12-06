# S01D: Requirement trace test

Wave 2. Model class: low-budget implementer (parsing of Markdown tables). Size: S. Slice: 1.

## 1. Goal

Add the trace check that [components-and-allocation.md §4](../../architecture/components-and-allocation.md#4-checks) asks for, and extend it to the roadmap: each system requirement has a component, a slice, a roadmap step and a VAL; each component has a system requirement.
The test runs with the other tests, so a change of the documents that breaks the trace fails the build.

- System requirements delivered: none. The step guards the trace of all 123 of them.
- Acceptance scenarios moved forward: none.

## 2. Depends on

| Step | What it gives |
|---|---|
| S01A | The package, `pyproject.toml` and `pytest.ini` with `testpaths = testes tests` |

## 3. Architecture slice

No runtime component. The module is a developer tool inside the package, so the verifier can call it as a command.

### 3.1 Module

`organon/devtools/trace.py`:

| Function | Reads | Returns |
|---|---|---|
| `system_requirement_ids(path) -> list[str]` | `docs/requirements/system-requirements.md`: the first cell of each table row that starts with `` `SYS_STUDY_ `` | The ids in file order |
| `component_ids(path) -> list[str]` | `docs/architecture/components-and-allocation.md` §2: first cell of each row that starts with `` `CMP_ `` | Component ids |
| `component_requirements(path) -> dict[str, set[str]]` | Same file §2: the last cell of each component row | Requirements per component |
| `allocation(path) -> dict[str, set[str]]` | Same file §3 | Components per requirement |
| `slice_requirements(path) -> dict[str, set[str]]` | `docs/architecture/implementation-slices.md`, column "System requirements" | Requirements per slice number |
| `step_covers(folder) -> dict[str, dict[str, set[str]]]` | `docs/roadmap/steps/*.md`: each `# covers:` line under a `Scenario: VAL_DEV_<step>_<n>` line | Per step: VAL id to the `SYS_STUDY_` ids of its covers line |
| `roadmap_table_steps(path) -> set[str]` | `docs/roadmap/README.md` §5 table | Step ids |
| `check(root: Path) -> TraceReport` | All of the above | `TraceReport` (Pydantic): lists `requirement_without_component`, `component_without_requirement`, `unknown_component_in_allocation`, `requirement_without_slice`, `requirement_without_step_val`, `duplicate_val_ids`, `step_file_not_in_table`, `table_step_without_file`, and the counts `requirements`, `components`, `steps`, `vals` |

`python -m organon.devtools.trace [--root <repo>]` prints the report as JSON and exits 0 when every list is empty, else 1.

### 3.2 Parsing rules

1. A table row is a line that starts with `|`. Cells split on `|` that is not inside backticks.
2. An id is a word that matches `SYS_STUDY_[A-Za-z]+`, `CMP_[A-Za-z]+` or `VAL_DEV_[A-Z0-9]+_[0-9]+`. Marks after an id, such as `(gap study)`, are ignored.
3. A covers line is `# covers:` followed by a comma-separated list. The words `none` and text in parentheses are ignored.
4. The VAL id of a covers line is the id on the nearest `Scenario:` line above it in the same file.

### 3.3 Must not change

Any document under `docs/` (the test reads them only), `pscpp/`, `testes/`, `tools/verify/`, `tests/fixtures/corpus/`.

## 4. Frameworks and libraries

No new package: standard library `re` and `pathlib`, pydantic 2.14.4 (installed by S01A), pytest 9.2.0.

## 5. Files to create

```text
organon/devtools/__init__.py
organon/devtools/trace.py
tests/unit/docs/test_trace.py
tests/unit/docs/fixtures/mini/        a small copy of the four document kinds, 3 requirements, 2 components, 2 steps
```

## 6. Tests to write first

| Test | Proves |
|---|---|
| `test_trace.py::test_mini_fixture_is_clean` | The mini fixture gives empty lists and the counts 3, 2, 2 |
| `test_trace.py::test_requirement_without_component_is_reported` | A mini copy without one allocation row lists that requirement |
| `test_trace.py::test_component_without_requirement_is_reported` | A component row with an empty requirement cell is listed |
| `test_trace.py::test_requirement_without_step_val_is_reported` | A mini copy without one covers line lists the requirement |
| `test_trace.py::test_duplicate_val_id_is_reported` | Two scenarios with the same id are listed |
| `test_trace.py::test_marks_after_ids_are_ignored` | `` `SYS_STUDY_X` (gap study) `` parses as `SYS_STUDY_X` |
| `test_trace.py::test_repository_trace_is_clean` | `check(repo root)` gives empty lists for the real documents and at least 123 requirements and 33 components |

## 7. VALs

Setup: [protocol §3](../verification-protocol.md#3-setup-from-a-clean-clone) with `STEP=S01D`. No server is needed.

```gherkin
Scenario: VAL_DEV_S01D_1 The trace of the repository is complete
  # covers: none (guards the trace of every SYS_STUDY_ requirement)
  Given the documents of the clean clone
  When the verifier runs the trace tool
  Then every list of the report is empty and the counts are at least 123 requirements, 33 components and 53 steps
```

```bash
run_val.sh VAL_DEV_S01D_1 -- "python -m organon.devtools.trace > $EVIDENCE/trace.json && jq -e '(.requirement_without_component + .component_without_requirement + .unknown_component_in_allocation + .requirement_without_slice + .requirement_without_step_val + .duplicate_val_ids + .step_file_not_in_table + .table_step_without_file | length) == 0 and .requirements >= 123 and .components >= 33 and .steps >= 53' $EVIDENCE/trace.json"
```

Pass condition: exit 0.

```gherkin
Scenario: VAL_DEV_S01D_2 A broken trace fails the tool
  # covers: none (guards the trace of every SYS_STUDY_ requirement)
  Given a copy of the documents where one allocation row is removed
  When the verifier runs the trace tool on the copy
  Then the tool exits 1 and names the requirement
```

```bash
run_val.sh VAL_DEV_S01D_2 -- "rm -rf $WORK/broken && mkdir -p $WORK/broken && cp -r docs $WORK/broken/ && sed -i '/^| \`SYS_STUDY_LoopbackServer\` | \`CMP_Launcher\` |$/d' $WORK/broken/docs/architecture/components-and-allocation.md && ! python -m organon.devtools.trace --root $WORK/broken > $EVIDENCE/broken.json && jq -e '.requirement_without_component | index(\"SYS_STUDY_LoopbackServer\") != null' $EVIDENCE/broken.json"
```

Pass condition: exit 0.

```gherkin
Scenario: VAL_DEV_S01D_3 The trace test runs with the other tests
  # covers: none (guards the trace of every SYS_STUDY_ requirement)
  Given the clean clone
  When the verifier runs pytest
  Then the trace tests run and pass
```

```bash
run_val.sh VAL_DEV_S01D_3 -- "python -m pytest -q tests testes && python -m pytest -q --collect-only tests/unit/docs/test_trace.py | grep -q test_repository_trace_is_clean"
```

Pass condition: exit 0.

## 8. Out of scope

- A change of any document to make the trace pass. If the real documents fail the trace, report the gap; the supervisor corrects the documents.
- The checks of `VAL_STUDY_` scenarios against stakeholder requirements (the requirements README already covers them).
