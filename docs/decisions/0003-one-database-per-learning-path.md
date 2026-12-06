# 0003. One database per learning path

Status: superseded by [0013](0013-one-database-per-subject.md). Date: 2026-12-06.

The system requirement ids below are from the earlier draft. They are not in the approved [system requirements](../requirements/system-requirements.md).

Satisfies: `SYS_STUDY_DatabasePerPath`, `SYS_STUDY_WorkspaceRegistry`.

## Context

The PSCPP database (`desempenho/desempenho.sqlite`) holds all study history of the current learner. It must keep working, with no data loss. New learning paths need the same schema.

## Decision

Each learning path has its own SQLite file (WAL mode), with the shared schema and its own migration track `study_migration`. The workspace registry lists the files. A cross-path view, when needed, uses `ATTACH DATABASE` in read-only mode.

## Alternatives

- **One database for all learning paths with a `learning path_id` column on every table.** Cross-learning path queries are simple, but every legacy table needs a new column and every query a new filter. The PSCPP migration then changes every table at once.
- **A server database (PostgreSQL).** Needs a running service on a laptop and a phone setup that has none today.

## Consequences

- The PSCPP database becomes a learning path database without moving or rewriting it.
- Backup, export and sharing of one learning path are a file copy.
- A learning path cannot corrupt another learning path's data.
- Cross-learning path totals (time spent per week on all learning paths) need `ATTACH`; this is a small cost for a feature that is rare.
