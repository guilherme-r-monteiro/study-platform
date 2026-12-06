# Decision records

Each record states one significant choice for the subject-agnostic platform. Status values: `proposed`, `accepted`, `superseded`.

| # | Decision | Status |
|---|---|---|
| [0001](0001-subject-packaging.md) | A subject is a folder with a manifest, a database and enabled plugins | proposed |
| [0002](0002-tool-interface-for-claude.md) | One operation registry exposed as CLI, MCP server and HTTP API | proposed |
| [0003](0003-one-database-per-subject.md) | One SQLite database per subject | proposed |
| [0004](0004-evolve-in-place-with-views.md) | Evolve the current code in place; migrate PSCPP through views, then flip storage per group | proposed |
| [0005](0005-english-for-code-and-docs.md) | English for new code, schema and docs; Portuguese UI text stays | proposed |
| [0006](0006-no-llm-calls-inside-the-platform.md) | The platform does not call an LLM; Claude works through the tools | proposed |
| [0007](0007-plan-in-minutes-with-adaptive-ratios.md) | Plan in minutes, adapted by adherence and estimate-correction ratios | proposed |
| [0008](0008-fsrs-for-items-and-cycles-for-topics.md) | FSRS schedules items; review cycles with active recall schedule topics | proposed |
