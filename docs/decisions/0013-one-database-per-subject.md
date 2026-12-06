# 0013. One SQLite database and one file folder per subject

Status: proposed. Date: 2026-12-06.

Supersedes: [0003](0003-one-database-per-learning-path.md).

Satisfies: `SYS_STUDY_LocalData`, `SYS_STUDY_RawCorpus`, `SYS_STUDY_PathChoice`, `SYS_STUDY_InputRecord`.

## Context

Decision 0003 gave each learning path its own database.
The approved requirements put more than one learning path over one corpus (`SYS_STUDY_PathChoice`), and the corpus belongs to a subject.
The existing installation has one SQLite database in WAL mode, with numbered migrations, and it works well on one laptop.

## Decision

- Each subject has one SQLite database (WAL mode) and one folder of files: raw corpus, figures, input files, speech.
- All paths, items, inputs and schedules of the subject are in that database. Cross-path queries in a subject are normal joins.
- `registry.json` in the data home lists the subjects and the active path. Installed plugins are in the data home, shared by all subjects, and enabled per path.
- Migrations run in order, after an online backup with an integrity check.
- The existing database becomes one subject without a move ([0004](0004-evolve-in-place-with-views.md)).

## Alternatives

- **One database per path (0003).** Two paths over one corpus would copy the corpus or need `ATTACH` for every corpus read.
- **One database for all subjects.** Simple totals across subjects, but a large file, and a fault in one subject touches all.
- **A server database (PostgreSQL).** Needs a running service on the laptop, with no gain for one learner.

## Consequences

- A backup of a subject is a copy of its folder.
- Totals across subjects (time per week) read each database in turn; this is rare.
