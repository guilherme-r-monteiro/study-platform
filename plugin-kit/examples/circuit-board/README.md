# circuit-board

Worked example of a tool plugin (`tool@1`): a DC circuit board with batteries, resistors, LEDs and switches.
It was made with `organon plugin new --kind tool --id circuit-board`. Items use it through the core item type `tool-task@1`.

## State

| Field | Content |
|---|---|
| `parts[]` | `id`, `type` (`battery`, `resistor`, `led`, `switch`), `value` (`9 V`, `470 ohm`, `1 kohm`, `red`, `closed`), `pins` (`<id>.a`, `<id>.b`), `x`, `y` |
| `wires[]` | `from` and `to`: two pin ids |
| `probes` | Part id to `{"volts", "amperes"}`, as the frame computed them. `volts` is the voltage of pin `a` minus pin `b`; `amperes` is the current from `a` to `b` through the part |

## Solver

`frame/solver.js` (browser) and `worker/solver.py` (worker) implement the same model and give the same values within 1e-6 (`fixtures/solver`).

| Part | Model |
|---|---|
| Battery | Ideal voltage source; `a` is the positive pin |
| Resistor | `value` ohms |
| LED | Off below the forward voltage (red 1.8 V, green 2.1 V, blue 3.0 V, white 3.0 V): 0 A, with a leak of 1 GΩ for the node voltages. On: forward voltage plus 10 ohm. Lit at 1 mA or more. `a` is the anode |
| Switch | `closed`: 0.001 ohm; `open`: no connection |
| Method | Modified nodal analysis on the nets of the wires, with one reference net per connected group; the LED states come from at most 20 iterations |

A short circuit or a loop of batteries has no solution. The frame shows a message, and the checks that need probe values fail.

## Checks

The worker (`worker/checks.py`) never trusts `state.probes`. It computes the probes again from `parts` and `wires`.

| Check | Parameters | Passes when |
|---|---|---|
| `led_lit` | `part` | The LED current is 1 mA or more |
| `probe_in_range` | `probe`, `quantity` (`volts` or `amperes`), `min`, `max` | The computed value is in the range |
| `part_count` | `type`, `min`, `max` | The count of parts of `type` is in the range |

The method `check` takes `{"state", "checks": [...]}` and gives `{"results": [{"check", "passed", "message"}], "computed": {...}}`. It also takes the single form of the tool contract, `{"state", "check", "params"}`, and gives `{"passed", "message"}`.

## Frame

A part bin (`bin-resistor`, `bin-led`, `bin-switch`), a board of 900 CSS pixels that scrolls sideways in its box, wires by two taps on two pins (`pin-<pin id>`), the value field of the selected part, the probe values and the LED state (`led-<id>-state`: `lit` or `off`), and a Submit button (`cb-submit`). Submit sends `{"state": ...}`.

## Fixtures

`fixtures/states` (start, correct, no-resistor, open, tampered), `fixtures/checks` (the check cases against the named states), `fixtures/solver` (states with their expected probes) and `fixtures/roundtrip`.

Run `organon plugin check plugin-kit/examples/circuit-board`.
