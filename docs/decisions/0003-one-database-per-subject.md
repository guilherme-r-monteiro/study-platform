# 0003. One database per subject

Status: proposed. Date: 2026-12-06.

## Context

The PSCPP database (`desempenho/desempenho.sqlite`) holds all study history of the current learner. It must keep working, with no data loss. New subjects need the same schema.

## Decision

Each subject has its own SQLite file (WAL mode), with the shared schema and its own migration track `study_migration`. The workspace registry lists the files. A cross-subject view, when needed, uses `ATTACH DATABASE` in read-only mode.

## Alternatives

- **One database for all subjects with a `subject_id` column on every table.** Cross-subject queries are simple, but every legacy table needs a new column and every query a new filter. The PSCPP migration then changes every table at once.
- **A server database (PostgreSQL).** Needs a running service on a laptop and a phone setup that has none today.

## Consequences

- The PSCPP database becomes a subject database without moving or rewriting it.
- Backup, export and sharing of one subject are a file copy.
- A subject cannot corrupt another subject's data.
- Cross-subject totals (time spent per week on all subjects) need `ATTACH`; this is a small cost for a feature that is rare.
