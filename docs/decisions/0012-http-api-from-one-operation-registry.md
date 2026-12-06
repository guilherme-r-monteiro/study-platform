# 0012. One operation registry gives the HTTP API, the OpenAPI description and the command line

Status: proposed. Date: 2026-12-06.

Supersedes: [0002](0002-tool-interface-for-claude.md).

Satisfies: `SYS_STUDY_ApiOperations`, `SYS_STUDY_ApiDescription`, `SYS_STUDY_ApiValidation`, `SYS_STUDY_AgentGuide`.

## Context

Decision 0002 gave Claude an MCP server with setup operations only.
The approved requirements ask for an HTTP API with an OpenAPI description for an agent of any vendor, and the agent now also reads records, writes agent grades and installs plugins.
The existing server already uses FastAPI and Pydantic.

## Decision

- Each operation is one function with Pydantic input and output models, in one registry.
- The registry generates the HTTP routes under `/api/v1`, the OpenAPI 3.1 description and the `organon` command line.
- A request that breaks its schema gets status 422 with `{"errors": [{"field", "code", "message"}]}`. Domain errors use the same shape with a typed code.
- Long work returns a job id.
- The web interface uses the same API.
- No MCP server in the core. An agent that prefers MCP can use a generic OpenAPI-to-MCP bridge.

## Alternatives

- **MCP server as the main interface.** Ties the platform to agents with MCP support; the requirements name HTTP and OpenAPI.
- **GraphQL.** One endpoint and flexible reads, but a weaker fit for jobs, file uploads and typed errors, and no gain for one client kind.
- **Hand-written routes.** Drift between the routes, the description and the command line.

## Consequences

- A new feature is one operation and its tests.
- A contract test checks that each operation in the agent guide exists in the OpenAPI description.
