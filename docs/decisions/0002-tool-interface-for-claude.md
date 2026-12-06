# 0002. Tool interface for Claude

Status: proposed. Date: 2026-12-06.

## Context

Claude uses the platform today through skills that run scripts and Python modules (`scripts/simulado.py`, `python -m pscpp.feedback`) and through direct SQL. The commands differ in shape and output. New features must be easy to add, and Claude must use them at once.

## Decision

- Each business operation is one function with a typed input model and a typed output model (Pydantic), recorded in an operation registry.
- The registry generates three surfaces: a CLI (`study <group> <op> --json`), an MCP server (stdio first, one tool per operation), and an HTTP API (`/api/ops/<name>`).
- Multi-step workflows stay in Claude Code skills that call the tools.
- `query.readonly` gives Claude read-only SQL (`mode=ro`, single `SELECT`) for analysis questions.

## Alternatives

- **MCP server only.** Good for Claude, but no shell use, harder to test, and no use without an MCP client.
- **CLI only.** Works everywhere, but Claude Desktop and other clients need MCP, and the JSON schema of each tool is lost.
- **HTTP API only.** Needs the server running; tool descriptions are not available to Claude.
- **Hand-written surfaces per operation.** Three copies to keep in step; the main cause of drift.

## Consequences

- Adding a feature means one operation and its tests; it appears in all three surfaces.
- Screens with special layouts keep their own routes, and these routes call the same services.
- The MCP library version must be fixed in `requirements.txt` and checked against its documentation when slice 4 starts.
