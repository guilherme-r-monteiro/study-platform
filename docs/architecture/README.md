# Subject-agnostic study platform: architecture

Status: proposal for review. No implementation exists yet.
Date: 2026-12-06.

## Purpose

The platform today serves one learning path: the PSCPP exam (November 2027).
The target is a platform that serves any learning path. The platform has no knowledge of the subject. A learning path supplies the subject.

The scope of this design is the **platform**. The platform delivers a complete **learning-path blueprint**: the format, the contract and the setup steps that a new learning path fills. A new learning path needs no platform change.

For each learning path, the platform does these tasks without an LLM:

1. It consolidates a corpus of material into content units.
2. It runs active reading, active recall and practice tests on those units.
3. It schedules reviews with spaced repetition.
4. It builds a study plan that fits the time the learner gives, and adapts to the time the learner really spends.
5. It records performance over time.

**Claude has one role: to set up a new learning path through the blueprint.** The platform exposes the setup tools for that role. Study sessions, scheduling, recall, tests and progress run with no LLM in the loop.

The existing PSCPP installation and its database must keep working at every step.

## Documents

| Document | Content |
|---|---|
| [../requirements/](../requirements/README.md) | Stakeholder requirements (`REQ_STUDY_*`), acceptance scenarios (`VAL_STUDY_*`) and system requirements (`SYS_STUDY_*`) that this architecture satisfies |
| [components-and-allocation.md](components-and-allocation.md) | Components (`CMP_*`) and the allocation of each system requirement |
| [learning-path-blueprint.md](learning-path-blueprint.md) | The blueprint: package format, contract, validation and setup steps of a learning path |
| [domain-model.md](domain-model.md) | Learning path, corpus, content units, items, attempts, and the data model |
| [learning-engine.md](learning-engine.md) | Shared engine: FSRS, topic review cycles, active recall, active reading, performance history |
| [study-plan.md](study-plan.md) | Study plan and the time budget that adapts to measured session time |
| [extension-and-tools.md](extension-and-tools.md) | Platform plugins, the operation registry, and the setup tools for Claude |
| [pscpp-mapping-and-migration.md](pscpp-mapping-and-migration.md) | Each current PSCPP feature in the new structure, and the migration path without data loss |
| [implementation-slices.md](implementation-slices.md) | Ordered implementation slices and open questions |

Decision records are in [../decisions/](../decisions/README.md).

## Overview

```mermaid
flowchart TB
    claude[Claude: setup only] --> setup[Setup tools: MCP server and CLI]
    setup --> blueprint[Learning-path blueprint files]
    blueprint --> apply[Validate and apply]
    learner[Learner: browser or phone] --> web[Web UI]
    web --> api[HTTP API]
    apply --> core[Core services]
    api --> core
    core --> engine[Learning engine]
    core --> planner[Study planner]
    core --> plugins[Platform plugins]
    engine --> store[(Learning-path database: SQLite)]
    planner --> store
    plugins --> store
    core --> registry[(Workspace registry)]
```

## Core principles

1. **The platform is subject-agnostic.** No rule, term or file of a specific subject is in the platform core. A learning path brings its subject as data.
2. **A new learning path is data, not code.** It is a blueprint package that the platform validates and applies. Behavior that a blueprint cannot express is a platform plugin, and it is added once for all learning paths.
3. **No LLM in the study loop.** The platform has no LLM client. Every grading rule is deterministic or a learner self-rating against a reference answer.
4. **Claude sets up learning paths only.** Claude writes and applies blueprints through the setup tools. Claude does not run sessions, grade answers or change the plan.
5. **One source of truth per learning path.** Each learning path has one SQLite file with numbered migrations.
6. **Every number is traceable.** A displayed value is a count or a ratio of rows in the database.
7. **Pure functions for rules.** Scheduling, priority and plan rules are pure functions with unit tests.
8. **Local first.** The server listens on 127.0.0.1 only. Remote access goes through a private network such as Tailscale.
9. **Origins stay separate.** Items from an external course, from the setup and from the learner have different origins in the data and on screen.
10. **Source files are read only.** The platform never moves, deletes or rewrites a source file or an audio recording.
11. **The learner decides.** The plan proposes; the learner confirms recall ratings and accepts or changes the plan.

## Terms

| Term | Meaning | Current PSCPP name |
|---|---|---|
| Learning path | What the learner wants to learn, with its own corpus, plan and database | the whole Base PSCPP |
| Blueprint | The files that define a learning path, in the format of [learning-path-blueprint.md](learning-path-blueprint.md) | none |
| Source | One document of the corpus (book, law, lesson file, word list) | `obra` |
| Unit | Smallest piece of content that is tracked (section) | `biblio_secao` |
| Passage | Paragraph or sentence inside a unit | `biblio_paragrafo` |
| Topic | Group of units that the plan schedules together | `giro_topico` |
| Review cycle | One complete review of a topic | `giro` |
| Item | Something the learner answers: question, flashcard, cloze, audio clip | `questao`, `card` |
| Attempt | One answer to an item, with result and time | `resposta`, `card_revisao` |
| Session | Measured period of study | `sessao_estudo`, `sessao` |
| Practice test | Fixed set of items answered under test conditions | `simulado` |
| Outline | Official list of what the exam or goal covers | `edital` (Anexo 2-A) |
