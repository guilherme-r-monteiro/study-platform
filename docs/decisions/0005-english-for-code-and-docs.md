# 0005. English for new code, schema and docs

Status: proposed. Date: 2026-12-06.

Satisfies: no system requirement. This is a convention of the repository.

## Context

The code, schema, docs and UI text are in Portuguese. The user wants to publish the platform on GitHub as a general tool. The current learner reads Portuguese.

## Decision

- New code, new table and column names, new docs and decision records are in English.
- Existing Portuguese code and tables keep their names until their group moves (see [0004](0004-evolve-in-place-with-views.md)). No rename of existing code is part of the design work.
- UI text is kept in message catalogs, so that Portuguese stays the default for the current learner and English can be added.
- The PSCPP plugin may keep Portuguese domain words (for example "giro", "edital") in its own data, because they are the exam's terms.

## Alternatives

- **All Portuguese.** Fits the current learner, but limits the public audience.
- **Rename all existing code to English now.** Large diff with no behavior gain, and high risk during exam preparation.

## Consequences

- Readers of the repository see two languages for some time. The mapping tables in [migration.md](../architecture/migration.md) give the link.
- Existing Portuguese docs in `docs/plataforma/` stay as the history of the PSCPP work.
