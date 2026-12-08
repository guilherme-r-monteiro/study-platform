# tool-task

Core item type `tool-task@1`. It has no frame of its own: the item view is the frame of the tool that `body.tool` names, for example `circuit-board@1`.

| Part | Content |
|---|---|
| Body | `prompt`, `tool` (`<tool id>@<major>`), `start_state` (valid against the state schema of the tool) |
| Answer | `checks`: 1 to 20 objects, each with `check` and the parameters of that check |
| Input | `state`: the final state of the tool frame |
| Grade | `organon.engine.grade.tool_checks.grade_tool_state`: the worker of the tool computes the checks again from the state, or the checks run as state recipes when the tool has no worker. Score = passed checks ÷ all checks; one feedback line per check, `✔` or `✘` |
| Thresholds | Below 0.5 the rating is 1; at 1.0 the rating is 3 |

`get_item_types` gives `"view": "tool"`, `"view_url": null`, and one entry in `tools` per tool that is enabled for the path, with its `needs` and `checks`.
An item of this type needs what its tool needs.

The grade fixtures use the state recipes (`state_field_range`, `state_field_equals`, `state_count_where`) as check names, so that `organon plugin check` runs them without a tool.
