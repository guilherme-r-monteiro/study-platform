# 0001. Subject packaging

Status: proposed. Date: 2026-12-06.

## Context

The platform has one subject today, and its paths and rules are in `pscpp/config.py` and in code. A new subject (Spanish) needs its own corpus, plan, data and rules. The learner must create a subject with Claude's help, without code changes.

## Decision

A subject is a folder with:

- `subject.toml`: id, title, languages, goal, enabled plugins, plan parameters, and paths to data that lives elsewhere;
- one database file (see [0003](0003-one-database-per-subject.md));
- a corpus folder, or paths to existing folders.

A workspace file `workspace.toml` lists the subjects and the active one. Subject-specific behavior is a plugin behind a typed protocol, enabled by name in the manifest. External plugins register with the Python entry point group `study.plugins`.

## Alternatives

- **Subject as a row in one shared configuration table.** Simpler to list, but a subject is then not portable and its paths mix with the others.
- **Subject as a separate code fork.** No shared engine; every improvement must be copied.
- **Subject configuration only in Python modules.** Every new subject needs code; Claude must write code to create one.

## Consequences

- A new subject needs only a manifest and a corpus. Code is needed only for a new plugin.
- The PSCPP manifest points to the current paths, so no file moves.
- The manifest schema is a public contract. A change needs a version field and a migration of the manifest.
