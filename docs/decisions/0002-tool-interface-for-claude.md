# 0002. Operation registry and a setup-only tool surface for Claude

Status: superseded by [0012](0012-http-api-from-one-operation-registry.md). Date: 2026-12-06.

The system requirement ids below are from the earlier draft. They are not in the approved [system requirements](../requirements/system-requirements.md).

Satisfies: `SYS_STUDY_OperationRegistry`, `SYS_STUDY_CommandLine`, `SYS_STUDY_SetupTools`, `SYS_STUDY_SetupOnlyMcp`.

## Context

Claude uses the platform today through skills that run scripts and Python modules (`scripts/simulado.py`, `python -m pscpp.feedback`) and through direct SQL. Claude must now have one role: to set up learning paths. Contributors must add features easily.

## Decision

- Each business operation is one function with typed input and output models (Pydantic), in one registry. Each operation has a group: `setup` or `study`.
- The registry generates the CLI (all operations, JSON output) and the HTTP API (all operations, used by the web UI).
- The MCP server is generated from the `setup` group only: catalog, schema, init, ingest, unit read, search, validate, apply, activate, job status.
- One Claude Code skill, `new-learning-path`, holds the setup workflow on top of these tools.

## Alternatives

- **MCP server with all operations.** Gives Claude a role in study, which the user does not want.
- **CLI only for setup.** Works, but loses the typed tool descriptions that MCP gives Claude.
- **Hand-written surfaces per operation.** Three copies to keep in step; the main cause of drift.

## Consequences

- Adding a feature means one operation and its tests.
- A test checks that the MCP tool list equals the setup group.
- The MCP library version must be fixed in `requirements.txt` and checked against its documentation when slice 18 starts.
