# Steps

Shows a prompt and 1 to 12 ordered steps. Each step has its own input, its own recipe and its own weight. The grade is the weighted mean of the step grades. The grade service stores one score per step in `grade.steps_json`.

Input kind and step recipe go together:

| `input_kind` | Step recipes |
|---|---|
| `text` | `text`, `exact` (the input gives `text` and `value`) |
| `number` | `numeric` (needs the `numeric` item type; `unit` of the step is the default unit) |
| `choice` | `choice` (options numbered from 0) |

Fading: a body with `fading` is a worked example. Each step shows its `solution` below its input. A step whose stored scores include `after_correct` scores of 1.0 (default 2, in every context) shows no solution. The session builder puts the hidden step ids into the session item body as `hidden_solutions`. Fading changes neither the schedule nor the progress scores.
