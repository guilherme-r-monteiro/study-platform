# 0015. Six plugin kinds on versioned contracts, with a plugin kit for agents

Status: proposed. Date: 2026-12-06.

Supersedes: [0009](0009-deterministic-grading-and-self-rating.md).

Satisfies: `SYS_STUDY_PluginKit`, `SYS_STUDY_PluginInstall`, `SYS_STUDY_ItemTypePlugin`, `SYS_STUDY_ItemTypeCatalog`, `SYS_STUDY_PartialScore`, `SYS_STUDY_GraderFeedback`, `SYS_STUDY_DeviceNeeds`, `SYS_STUDY_SourceFormats`, `SYS_STUDY_ToolEmbed`, `SYS_STUDY_StateCheck`, `SYS_STUDY_AudioGraderPlugin`, `SYS_STUDY_ExercisesAndTests`.

## Context

The learner wants the platform to stay simple now and to grow later: a circuit board for electronics, an interpreter for code, other tools when a subject needs them.
The learner wants agents to build these tools, with building blocks that the platform gives.
Decision 0009 fixed a list of item kinds with built-in grading. A fixed list cannot follow new subjects.

## Decision

- The platform has six plugin kinds: item type, tool, code runner, renderer, ingestor, audio grader. Each kind has one contract with a major version ([plugin-architecture.md](../architecture/plugin-architecture.md)).
- A plugin is a folder with `plugin.json`, its schemas, its browser part, its server part where needed, and its fixtures.
- An item type grades with a recipe from the grade library (exact, choice, text, numeric with units, symbolic, order, regions, tests, checks, steps, rubric, self) or with a worker function. Every grade runs on the computer of the learner, at once.
- The item types of the core are plugins on the same contract.
- The plugin kit in the repository has a template per kind, a contract document per kind and an offline test tool. `install_plugin` runs the same checks and enables a plugin for one named path only. A plugin with a server part also needs the confirmation of the learner in the web interface before it can be enabled ([decision 0016](0016-plugin-isolation.md)).
- Plugin versions follow semantic versioning. Items store the type id and its major version; inputs store the exact plugin version.

## Alternatives

- **A fixed list of item kinds (0009).** Each new subject needs a core change.
- **Plugins as Python packages from a package index.** Standard, but no browser part, no contract check, and the install gives code to the whole platform.
- **Embed an existing standard (H5P, PrairieLearn elements).** Good reference designs, but they need their own server or licenses that do not fit, and they do not cover ingestors or audio graders.

## Consequences

- A new kind of practice needs no core change. The agent proves it offline before the learner sees it.
- The core item types test the contract every day.
- A breaking contract change needs a new major version and a migration path for items.
