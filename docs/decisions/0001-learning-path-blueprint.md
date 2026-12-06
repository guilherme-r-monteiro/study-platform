# 0001. Learning path as a blueprint package

Status: superseded by [0011](0011-path-as-json-document-through-the-api.md). Date: 2026-12-06.

The system requirement ids below are from the earlier draft. They are not in the approved [system requirements](../requirements/system-requirements.md).

Satisfies: `SYS_STUDY_BlueprintFormat`, `SYS_STUDY_BlueprintApply`, `SYS_STUDY_PathIsData`, `SYS_STUDY_HistoryPreservedOnUpdate`.

## Context

The platform has one subject today, and its paths and rules are in `pscpp/config.py` and in code. The platform must be agnostic to the subject. A new learning path must need no platform change.

## Decision

A learning path is a folder of text files in the blueprint format (`learning-path-blueprint.md`, now removed): `path.toml`, `sources.toml`, `topics.toml`, optional `outline.toml`, an item bank in `items/*.jsonl`, optional tests and glossary, and the corpus. Each file has a versioned JSON Schema. The platform validates the folder and applies it to the database of the learning path. Apply is idempotent; removed entries are retired, and learner history is never changed.

A blueprint chooses only from the catalog of built-in parts. Behavior that the catalog does not have is a platform change, made once for all learning paths.

## Alternatives

- **Learning path as rows in a shared configuration table.** Not portable, not reviewable in a diff, and hard for Claude to write.
- **Learning path as Python code (a plugin per subject).** Every new subject needs code; the platform is then not agnostic.
- **Learning path as a separate fork.** No shared engine; every improvement must be copied.

## Consequences

- A new learning path needs only files. Claude writes them during setup.
- The blueprint schema is a public contract. A change needs a new `blueprint_version` and a migration of older blueprints.
- PSCPP becomes a learning path whose blueprint points to the existing data.
