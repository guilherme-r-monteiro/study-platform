# practice-task

Item type `practice-task@1`. A task with instructions and named metrics, each with a unit, a target and a direction (`higher` or `lower`). In each session the learner types one value per metric.

| Part | Content |
|---|---|
| Body | `instructions` (Markdown), `minutes` (1 to 240), `metrics` (1 to 8 objects with `name`, `label`, `unit`, `target`, `direction`) |
| Answer | `{}` (the targets are in the body) |
| Input | `values` (a number per metric of the body) and `notes` (up to 2000 characters, optional) |
| Grade | Recipe `metrics`. A metric meets its target when `value >= target` (`higher`) or `value <= target` (`lower`). Score = metrics that meet their target ÷ metrics; one feedback line per metric, `✔` or `✘` |
| Context | `practice`. A practice input does not change the schedule and does not count in the score per week |

The platform stores each value in `metric_value` and shows it as a series in the Progress section.
