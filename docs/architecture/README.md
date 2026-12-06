# Subject-agnostic study platform: architecture

Status: proposal for review. No implementation exists yet.
Date: 2026-12-06.

## Purpose

The platform today serves one subject: the PSCPP exam (November 2027).
The target is a platform that serves any subject that a learner chooses.
The first new subject is Spanish.

The platform does these tasks for each subject:

1. It consolidates a corpus of material into content units.
2. It supports active reading, active recall and practice tests on those units.
3. It schedules reviews with spaced repetition.
4. It builds a study plan that fits the time the learner gives, and adapts to the time the learner really spends.
5. It records performance over time.
6. It gives Claude a set of tools to read and change the same data.

The existing PSCPP installation and its database must keep working at every step.

## Documents

| Document | Content |
|---|---|
| [domain-model.md](domain-model.md) | Subject, corpus, content units, items, attempts, and the data model |
| [learning-engine.md](learning-engine.md) | Shared engine: FSRS, topic review cycles, active recall, active reading, performance history |
| [study-plan.md](study-plan.md) | Study plan and the time budget that adapts to measured session time |
| [extension-and-tools.md](extension-and-tools.md) | Subject plugins and the tool surface for Claude (CLI and MCP server) |
| [pscpp-mapping-and-migration.md](pscpp-mapping-and-migration.md) | Each current PSCPP feature in the new structure, and the migration path without data loss |
| [implementation-slices.md](implementation-slices.md) | Ordered implementation slices and open questions |

Decision records are in [../decisions/](../decisions/README.md).

## Overview

```mermaid
flowchart TB
    learner[Learner: browser or phone] --> web[Web UI]
    claude[Claude] --> tools[Tool surface: CLI and MCP server]
    web --> api[HTTP API]
    api --> core[Core services]
    tools --> core
    core --> engine[Learning engine]
    core --> planner[Study planner]
    core --> plugins[Subject plugins]
    plugins --> ingest[Corpus ingestion]
    plugins --> generate[Item generation]
    plugins --> grade[Grading]
    engine --> store[(Subject database: SQLite)]
    planner --> store
    plugins --> store
    core --> registry[(Workspace registry)]
```

## Core principles

These principles come from the current platform. They stay valid for every subject.

1. **One source of truth per subject.** Each subject has one SQLite file with numbered migrations.
2. **Every number is traceable.** A displayed value is a count or a ratio of rows in the database.
3. **Pure functions for rules.** Scheduling, priority and plan rules are pure functions with unit tests.
4. **The platform does not call an LLM.** Claude works through the tool surface. Claude generates and grades; the platform stores and schedules.
5. **Local first.** The server listens on 127.0.0.1 only. Remote access goes through a private network such as Tailscale.
6. **Origins stay separate.** Items from an external course, from Claude and from the learner have different origins in the data and on screen.
7. **Source files are read only.** The platform never moves, deletes or rewrites a source file or an audio recording.
8. **The learner decides.** The plan proposes; the learner confirms recall ratings and accepts or changes the plan.

## Terms

| Term | Meaning | Current PSCPP name |
|---|---|---|
| Subject | What the learner wants to learn, with its own corpus, plan and database | the whole Base PSCPP |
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
