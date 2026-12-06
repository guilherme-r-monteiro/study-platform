# 0023. The project is named Organon and is licensed under Apache-2.0

Status: accepted. Date: 2026-12-06.

Satisfies: `SYS_STUDY_InstallFromRepo` (the repository that the learner installs from has a name and a license). It is also a convention of the repository.

## Context

The design used `study` as a working name. The platform will be published on GitHub, so it needs a name and a license.
The license decides which plugins can use which libraries. Plugins in sandboxed frames are separate programs, and some useful tools are GPL (for example CircuitJS1 and chess engines).

## Decision

- The project is named **Organon**. In Aristotle, the organon is the set of tools of thought. The name fits a platform whose core grows through tools.
- The package, the command and the data folder variable use the name: `organon`, `organon serve`, `organon plugin new`, `ORGANON_HOME`.
- Requirement ids keep their prefix (`REQ_STUDY_`, `SYS_STUDY_`, `VAL_STUDY_`).
- The license is **Apache-2.0**. The `LICENSE` file at the repository root holds its full text.

## Reasons for Apache-2.0

- It is permissive: anyone can use, change and share the platform, also in other projects.
- It has an explicit patent grant, which MIT does not have.
- Plugins can have their own licenses. A GPL tool in a sandboxed frame is a separate program, so it can be used with the platform.

## Alternatives

- **MIT.** Shorter and permissive, but with no patent grant.
- **AGPL-3.0 or GPL-3.0.** Keeps changes open, but limits reuse of the platform in other projects, and makes the line between the core and plugins harder.

## Consequences

- New source files need no license header; the `LICENSE` file covers the repository.
- Third-party libraries in the repository and in plugins keep their own licenses. A plugin states its license as an SPDX id in its manifest.
- Code from the existing installation, written by the same author, is covered by the same license.
