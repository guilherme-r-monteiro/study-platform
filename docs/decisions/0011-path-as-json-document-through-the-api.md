# 0011. A learning path is a versioned JSON document that the agent writes through the API

Status: proposed. Date: 2026-12-06.

Supersedes: [0001](0001-learning-path-blueprint.md).

Satisfies: `SYS_STUDY_PathSchema`, `SYS_STUDY_PathAccept`, `SYS_STUDY_PathErrors`, `SYS_STUDY_PathUpdate`, `SYS_STUDY_PathGoal`, `SYS_STUDY_PathUnits`, `SYS_STUDY_PathChoice`.

## Context

Decision 0001 made a learning path a folder of TOML and JSONL files that Claude writes and the platform applies.
The approved requirements change two facts: an agent of any vendor works through an HTTP API, and the corpus belongs to a subject with more than one path over it.
Sources, units and items now enter through their own API operations, with citation checks.

## Decision

- A learning path is one JSON document: goal, deadline, time target, desired retention, ordered leaf units, groups and voice settings ([agent-api.md](../architecture/agent-api.md#23-learning-paths)).
- A versioned JSON Schema defines it. `get_path_schema` returns the schema; `put_path` validates the document and returns each error with its JSON pointer.
- Each `put_path` stores a new version. Items of units that stay keep their inputs and schedules. Items of units that leave are retired, with their records.
- Items are not part of the path document. They enter through `add_items`, one validated batch at a time.

## Alternatives

- **Blueprint folder (0001).** Good for a diff, but the agent must write files on the computer, and the platform must apply a whole folder. An item with a wrong quote fails late.
- **Rows through many small operations.** Each change of order needs many calls, and a half-written path is visible.

## Consequences

- An agent of any vendor writes a path with one call and gets each error at once.
- The path schema is a public contract with its own version.
- An export of a path is the JSON document plus the item list.
