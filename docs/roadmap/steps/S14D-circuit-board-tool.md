# S14D: Tool-task item type and the circuit board tool

Wave 5. Model class: strong model (a DC solver shared by a frame and a worker, and the first tool plugin). Size: L. Slice: 14.

## 1. Goal

Add the core item type `tool-task@1`, and build the first tool plugin, `circuit-board`, with the plugin kit, as in [plugin-architecture.md §8.1](../../architecture/plugin-architecture.md#81-electronics-a-circuit-board-tool).
The tool shows a board in a sandboxed frame, loads the start state of the item, and returns the final state as the input.
The worker of the plugin computes the circuit again from the parts and the wires, and runs the named checks. It never trusts the probe values that the frame sends.
Because the plugin has a server part, it needs the confirmation of the learner before it can be enabled ([decision 0016](../../decisions/0016-plugin-isolation.md)).

- System requirements delivered: `SYS_STUDY_ToolEmbed`, `SYS_STUDY_StateCheck`.
- Acceptance scenarios moved forward: `VAL_STUDY_PracticeWithFeedback` (tool practice built with the kit).

This step runs before the session builder (S07B) exists. Its VALs prove the plugin, the kit checks, the install with the confirmation, the catalog and the worker grade. The end-to-end run through Today, and the exclusion from phone sessions, are in the smoke VALs of S17A.

## 2. Depends on

| Step | What it gives |
|---|---|
| S02E | The pattern of a built-in item type; through S02B the `checks` recipe; through S02C the frame host, the kit frame checks and the harness; through S02D `install_plugin`, `confirm_plugin`, `enable_plugin`, `get_item_types`, the plugin workers and `PluginHost.call_worker`; through S02A `organon plugin new --kind tool`, `check` and `pack` |

## 3. Architecture slice

Components: `CMP_BuiltinItemTypes`, `CMP_FrameHost`, `CMP_GradeService`, `CMP_PluginHost`, `CMP_PluginKit`.
Read first: [plugin-architecture.md §4.1, §4.2, §5, §7, §8.1](../../architecture/plugin-architecture.md), [decision 0016](../../decisions/0016-plugin-isolation.md), the [README §8.1 interface ledger](../README.md#81-interface-ledger).

### 3.1 Core item type `tool-task@1`

Plugin folder `plugins/builtin/tool-task/`. Manifest: `id` `tool-task`, `version` `1.0.0`, `kind` `item-type`, `contract` `item-type@1`, `license` `Apache-2.0`, no `frame` of its own (`"frame": null` with `kind_fields.view` = `"tool"`), `kind_fields` `{"grade": {"recipe": "checks"}, "thresholds": {"fail_below": 0.5, "pass_at": 1.0}, "self_rated": false}`.

| Schema | Content |
|---|---|
| Body | `{"prompt": string (required), "tool": string matching `^[a-z0-9-]+@[0-9]+$` (required), "start_state": object (required; valid against the state schema of the tool)}` |
| Answer | `{"checks": array (1 to 20) of objects with "check": string (required) and the parameters of that check}` |
| Input | `{"state": object (required; valid against the state schema of the tool)}` |

Rules:

1. The item view of a `tool-task` item is the frame of the tool named in `body.tool`. `get_item_types` returns `"view_url": null` and `"view": "tool"` for `tool-task@1`. The web interface asks the frame host to mount the tool frame with `init.state = body.start_state`. On `submit`, the input is `{"state": <state of the frame>}` (`SYS_STUDY_ToolEmbed`).
2. The `needs` of a `tool-task` item are the `needs` of its tool. `get_item_types` reports them per enabled tool in `"tools": [{"tool": "circuit-board@1", "needs": {...}, "checks": {...}}]`.
3. Grade (`SYS_STUDY_StateCheck`): the grade service calls `organon/engine/grade/tool_checks.py::grade_tool_state(host, tool_ref, state, checks) -> GradeResult`:
   - It validates `state` against the state schema of the tool.
   - It calls `host.call_worker(plugin_id, version, "check", {"state": state, "checks": checks}, timeout_s=5)` when the tool has a worker; else it runs each check as a recipe on state fields.
   - The worker returns `{"results": [{"check", "passed": bool, "message"}], "computed": {<the probe values that the worker computed>}}`.
   - It gives the result to the `checks` recipe of S02B: score = passed checks ÷ all checks; feedback = one Markdown line per check: `✔ <message>` or `✘ <message>`.
4. `add_items` (S06B, later) rejects a `tool-task` item whose `body.tool` is not enabled for the path, with `item_type_not_enabled` and the field `items[i].body.tool`. This step adds the check function `organon/items/tool_task_rules.py::check_tool_enabled(enabled_tools, body) -> None` and its unit test; S06B calls it.

### 3.2 Tool plugin `circuit-board`

Folder `plugin-kit/examples/circuit-board/`, made with `organon plugin new --kind tool --id circuit-board`. Manifest: exactly as in [plugin-architecture.md §8.1](../../architecture/plugin-architecture.md#81-electronics-a-circuit-board-tool), with `needs.devices` `["wide-screen"]` and the license `Apache-2.0` (the example is part of the repository).

State schema (`schemas/state.schema.json`):

| Field | Content |
|---|---|
| `parts[]` | `{"id": string, "type": "battery" or "resistor" or "led" or "switch", "value": string (for example "9 V", "470 ohm", "red", "closed"), "pins": [string, string] (pin ids "<part>.a" and "<part>.b"), "x": number, "y": number}` |
| `wires[]` | `{"from": pin id, "to": pin id}` |
| `probes` | Object: part id to `{"volts": number, "amperes": number}`; the frame fills it from its own solve |

Solver (`shared/solver` semantics; two implementations, one result):

| Part | Model |
|---|---|
| Battery | Ideal voltage source of `value` volts, `.a` is the positive pin |
| Resistor | `value` ohms (Pint-like text "470 ohm", "1 kohm") |
| LED | Off when the forward voltage is below `Vf` (red 1.8 V, green 2.1 V, blue 3.0 V, white 3.0 V); on: `Vf` plus a series resistance of 10 ohm; `.a` is the anode. "Lit" when the current is 1 mA or more |
| Switch | `closed`: 0.001 ohm; `open`: no connection |
| Method | Modified nodal analysis on the nets that the wires make; the LED state is found by iteration (at most 20 steps) |

- `frame/solver.js` (browser) and `worker/solver.py` (worker) implement the same model. The fixture set `fixtures/solver/*.json` gives a state and the expected probe values; both implementations must match them within 1e-6.
- `worker/checks.py` answers the worker methods `health` and `check`. `check` computes the probes again from `parts` and `wires`, ignores `state.probes`, and runs:

| Check | Parameters | Passes when |
|---|---|---|
| `led_lit` | `part` | The computed current of the LED `part` is 1 mA or more |
| `probe_in_range` | `probe`, `quantity` (`volts` or `amperes`), `min`, `max` | The computed value is in the range |
| `part_count` | `type`, `min`, `max` | The count of parts of `type` is in the range |

- The frame shows the board, a part bin (resistor, LED, switch), wire drawing by two taps on two pins, the value field of the selected part, and the probe values. It sends `activity` on each change, `state` on `get_state`, and `submit` on the "Submit" button (`data-testid="cb-submit"`). Each pin has `data-testid="pin-<pin id>"`; each part in the bin has `data-testid="bin-<type>"`.
- The frame content is 900 CSS pixels wide. On a narrow screen it reports its width in `resize` so the host scrolls it sideways; the item itself only enters computer sessions because of `wide-screen`.

Fixtures (`fixtures/`):

| Folder | Files |
|---|---|
| `states/` | `start.json` (battery `b1` 9 V and LED `d1` red, no wires); `correct.json` (b1, 470 ohm `r1`, d1 in series: LED current about 14.7 mA); `no-resistor.json` (b1 and d1 only: current over 20 mA); `open.json` (correct circuit with an open switch); `tampered.json` (= `no-resistor.json` with `probes.d1.amperes` set to 0.012) |
| `checks/` | One file per case `{"state": "<file>", "checks": [...], "expected": [true or false per check]}`: correct gives `[true, true]`; no-resistor gives `[true, false]`; open gives `[false, false]`; tampered gives `[true, false]` |
| `solver/` | The four states with the expected probes |
| `roundtrip/` | `start.json` and `correct.json` for the frame round trip |

### 3.3 Install with the confirmation

The example is not a built-in plugin: the agent installs it through the API, so it follows [decision 0016](../../decisions/0016-plugin-isolation.md):

1. `install_plugin {"source_path": "<repo>/plugin-kit/examples/circuit-board"}` gives `"state": "awaiting_confirmation"` and `"server_parts": ["worker/checks.py", "worker/solver.py"]`.
2. `enable_plugin` for a path gives 409 `plugin_not_confirmed`.
3. The learner opens `#/paths/plugins` (S02D) and taps "Confirm" (`data-testid="confirm-circuit-board"`). Then `enable_plugin` succeeds.

### 3.4 Must not change

The contracts of S02A, the frame host of S02C, the plugin host of S02D (only call it), the other built-in plugins, `tools/verify/`, `tests/fixtures/corpus/`, `pscpp/`, `testes/`.

## 4. Frameworks and libraries

No new package. Python standard library for the worker solver (no NumPy, so the worker starts fast). Plain JavaScript modules in the frame. Uses playwright 1.65.3 and jsonschema 4.26.0 through the kit.

## 5. Files to create or change

```text
plugins/builtin/tool-task/plugin.json  schemas/{body,answer,input}.schema.json  fixtures/grade/*.json  README.md
organon/engine/grade/tool_checks.py
organon/items/tool_task_rules.py
plugin-kit/examples/circuit-board/
  plugin.json  README.md
  schemas/state.schema.json
  frame/index.html  frame/main.js  frame/solver.js  frame/board.css
  worker/checks.py  worker/solver.py
  fixtures/states/*.json  fixtures/checks/*.json  fixtures/solver/*.json  fixtures/roundtrip/*.json
tests/unit/grade/test_tool_checks.py
tests/unit/items/test_tool_task_rules.py
tests/unit/plugins/test_circuit_solver.py
tests/integration/test_circuit_board_install.py
tests/e2e/test_circuit_board_frame.py
```

## 6. Tests to write first

| Test | Proves |
|---|---|
| `test_circuit_solver.py::test_python_solver_matches_fixtures` | Each `fixtures/solver` case within 1e-6 |
| `test_circuit_solver.py::test_led_off_below_forward_voltage` | A 1.5 V battery with a red LED gives 0 A |
| `test_circuit_board_frame.py::test_js_solver_matches_fixtures` | `solver.js` in headless Chromium gives the same values within 1e-6 |
| `test_tool_checks.py::test_worker_ignores_sent_probes` | The tampered state fails `probe_in_range`, and `computed.d1.amperes` is not 0.012 |
| `test_tool_checks.py::test_score_is_share_of_passed_checks` | One of two checks passed gives 0.5 |
| `test_tool_checks.py::test_invalid_state_is_rejected` | A state without `parts` gives `schema_violation` |
| `test_tool_task_rules.py::test_tool_not_enabled` | A body with `circuit-board@1` and no enabled tool raises `item_type_not_enabled` on `body.tool` |
| `test_circuit_board_install.py::test_enable_refused_until_confirmed` | Install gives `awaiting_confirmation`; enable gives 409; after the confirmation (through the web route with the server `Origin`), enable succeeds |
| `test_circuit_board_install.py::test_catalog_has_tool_needs` | `get_item_types` lists `tool-task@1` with `tools[0].needs.devices == ["wide-screen"]` |
| `test_circuit_board_frame.py::test_round_trip` | `start.json` loaded with `init` comes back equal from `get_state` |

## 7. VALs

Setup: [protocol §3](../verification-protocol.md#3-setup-from-a-clean-clone) with `STEP=S14D`, then `serve.sh start`.

```gherkin
Scenario: VAL_DEV_S14D_1 The circuit board passes the offline kit checks
  # covers: SYS_STUDY_ToolEmbed, SYS_STUDY_StateCheck
  Given the clean clone
  When the verifier runs organon plugin check on the circuit board and on tool-task
  Then every check passes, including the frame, the round trip, the check fixtures and the worker health
```

```bash
run_val.sh VAL_DEV_S14D_1.1 -- "organon plugin check plugin-kit/examples/circuit-board > $EVIDENCE/check-cb.json; jq -e '(.checks | all(.status == \"passed\")) and ([.checks[].id] | any(startswith(\"frame\"))) and ([.checks[].id] | any(startswith(\"checks\"))) and ([.checks[].id] | any(startswith(\"worker\")))' $EVIDENCE/check-cb.json"
run_val.sh VAL_DEV_S14D_1.2 -- "organon plugin check plugins/builtin/tool-task > $EVIDENCE/check-tt.json; jq -e '.checks | all(.status == \"passed\")' $EVIDENCE/check-tt.json"
```

Pass condition: both commands exit 0.

```gherkin
Scenario: VAL_DEV_S14D_2 A plugin with a server part is not enabled until the learner confirms it
  # covers: SYS_STUDY_ToolEmbed
  Given a subject with a bare path row
  When the agent installs the circuit board through the API
  Then the state is awaiting_confirmation with the server parts
  And enable_plugin is refused with plugin_not_confirmed
  And a confirm_plugin request without the server Origin is refused
  When the learner confirms it in the web interface
  Then enable_plugin succeeds for that path only
```

```bash
cat > "$WORK/s14d-install.json" <<JSON
{"steps": [
  {"op": "create_subject", "body": {"title": "Electronics", "language": "en"}, "save": {"subject": ".subject_id"}},
  {"op": "_test/create_path_row", "body": {"subject_id": "\${subject}", "path_id": "p-elec", "title": "Electronics"}},
  {"op": "_test/create_path_row", "body": {"subject_id": "\${subject}", "path_id": "p-other", "title": "Other"}},
  {"op": "install_plugin", "body": {"source_path": "$PWD/plugin-kit/examples/circuit-board"},
   "expect": ".state == \"awaiting_confirmation\" and (.server_parts | index(\"worker/checks.py\") != null)"},
  {"op": "enable_plugin", "body": {"subject_id": "\${subject}", "path_id": "p-elec", "plugin_id": "circuit-board", "major": 1},
   "expect_status": 409, "expect": ".errors[0].code == \"plugin_not_confirmed\""},
  {"op": "confirm_plugin", "body": {"plugin_id": "circuit-board", "version": "1.0.0", "decision": "confirm"}, "expect_status": 403}
]}
JSON
run_val.sh VAL_DEV_S14D_2.1 -- "apiseq.py $WORK/s14d-install.json --vars $EVIDENCE/vars.json"
run_val.sh VAL_DEV_S14D_2.2 -- "browse.py --val VAL_DEV_S14D_2 --profiles desktop --do 'goto:/#/paths/plugins' --do 'expect-text:[data-testid=\"plugin-card-circuit-board-1.0.0\"]=worker/checks.py' --do check:axe --do shot:before --do 'click:[data-testid=\"confirm-circuit-board-1.0.0\"]' --do 'expect-text:[data-testid=\"plugin-card-circuit-board-1.0.0\"]=confirmed' --do shot:after"
cat > "$WORK/s14d-enable.json" <<'JSON'
{"steps": [
  {"op": "enable_plugin", "body": {"subject_id": "${subject}", "path_id": "p-elec", "plugin_id": "circuit-board", "major": 1}, "expect": ".enabled | map(.plugin_id) | index(\"circuit-board\") != null"},
  {"op": "get_item_types", "body": {"subject_id": "${subject}", "path_id": "p-elec"}, "expect": "[.item_types[] | select(.type == \"tool-task@1\") | .tools[] | select(.tool == \"circuit-board@1\") | .needs.devices] == [[\"wide-screen\"]]"},
  {"op": "get_item_types", "body": {"subject_id": "${subject}", "path_id": "p-other"}, "expect": "[.item_types[] | select(.type == \"tool-task@1\") | .tools[]] | length == 0"}
]}
JSON
run_val.sh VAL_DEV_S14D_2.3 -- "apiseq.py $WORK/s14d-enable.json --vars $EVIDENCE/vars.json"
```

Pass condition: each command exits 0. In command 1, the `confirm_plugin` call from `apiseq.py` has no `Origin` header and must get status 403 with the code `confirmation_required_from_web`, as S02D defines it.

```gherkin
Scenario: VAL_DEV_S14D_3 The worker grades the final state and rejects a changed probe value
  # covers: SYS_STUDY_StateCheck
  Given the confirmed circuit board
  When the grade service grades the correct state, the state without a resistor and the tampered state
  Then the scores are 1.0, 0.5 and 0.5, and the tampered state does not get the sent probe value
```

```bash
run_val.sh VAL_DEV_S14D_3 -- python - <<'PY'
import json, os
from pathlib import Path
from organon.settings import load_settings
from organon.plugins.host import PluginHost
from organon.engine.grade.tool_checks import grade_tool_state
d = Path("plugin-kit/examples/circuit-board/fixtures/states")
checks = [{"check": "led_lit", "part": "d1"}, {"check": "probe_in_range", "probe": "d1", "quantity": "amperes", "min": 0.005, "max": 0.020}]
host = PluginHost(load_settings())
scores = {}
for name in ["correct", "no-resistor", "tampered"]:
    r = grade_tool_state(host, "circuit-board@1", json.loads((d / f"{name}.json").read_text()), checks)
    scores[name] = round(r.score, 3)
    if name == "tampered":
        assert "✘" in r.feedback
assert scores == {"correct": 1.0, "no-resistor": 0.5, "tampered": 0.5}, scores
print("ok")
PY
```

Pass condition: exit 0 and the last line of `out.txt` is `ok`.

```gherkin
Scenario: VAL_DEV_S14D_4 The board works in the frame host at desktop size and scrolls on phones
  # covers: SYS_STUDY_ToolEmbed
  Given the kit harness with the start state
  When the learner adds a resistor and wires the circuit on the desktop
  Then the harness reads a state with three parts and the LED is lit
  And on the phone profiles the page keeps 360 pixels and the board scrolls sideways in its box
```

```bash
run_val.sh VAL_DEV_S14D_4.1 -- "browse.py --val VAL_DEV_S14D_4 --profiles desktop --do 'goto:/_test/harness?dir=$PWD/plugin-kit/examples/circuit-board&fixture=fixtures/states/start.json&mode=frame' --do 'frame:iframe' --do 'click:[data-testid=bin-resistor]' --do 'click:[data-testid=\"pin-b1.a\"]' --do 'click:[data-testid=\"pin-r1.a\"]' --do 'click:[data-testid=\"pin-r1.b\"]' --do 'click:[data-testid=\"pin-d1.a\"]' --do 'click:[data-testid=\"pin-d1.b\"]' --do 'click:[data-testid=\"pin-b1.b\"]' --do 'expect-text:[data-testid=led-d1-state]=lit' --do 'click:[data-testid=cb-submit]' --do 'frame:main' --do 'expect-text:[data-testid=harness-output]=\"state\"' --do 'eval:(m => (m.state || m.input).parts.length)(JSON.parse(document.querySelector(\"[data-testid=harness-output]\").textContent))=3' --do check:axe --do check:no-external --do check:console-clean --do shot:wired"
run_val.sh VAL_DEV_S14D_4.2 -- "browse.py --val VAL_DEV_S14D_4 --profiles phone360,pixel7,iphone14 --do 'goto:/_test/harness?dir=$PWD/plugin-kit/examples/circuit-board&fixture=fixtures/states/correct.json&mode=frame' --do check:fits-width --do check:touch-targets --do check:no-external --do check:console-clean --do shot:phone"
```

Pass condition: both commands exit 0. The wire sequence draws a wire by two taps on two pins: b1.a to r1.a, r1.b to d1.a, d1.b to b1.b.

```gherkin
Scenario: VAL_DEV_S14D_5 The unit, integration and frame tests pass
  # covers: SYS_STUDY_ToolEmbed, SYS_STUDY_StateCheck
  Given the clean clone
  When the verifier runs pytest
  Then no test fails
```

```bash
run_val.sh VAL_DEV_S14D_5 -- "python -m pytest -q tests testes"
```

Pass condition: exit 0.

After the last VAL: `serve.sh stop`.

## 8. Out of scope

- Writing `tool-task` items through `add_items` and their run in Today (S06B calls `check_tool_enabled`; S07B, S07D run them; the smoke is in S17A).
- The exclusion of `wide-screen` items from phone sessions: S07B applies the needs; S17A proves it with this tool.
- AC circuits, transistors and other parts.
- Other tools. The kit README points to this example.
