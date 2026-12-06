# Organon: architecture

Status: proposal for review. Date: 2026-12-06.

This architecture satisfies the approved [stakeholder requirements](../requirements/stakeholder-requirements.md), [system requirements](../requirements/system-requirements.md) and [concept of operations](../concept/concept-of-operations.md).
It replaces the earlier design of 2026-12-06 (learning-path blueprint, setup-only tools), which came before these requirements.

## Purpose

Organon is the name of the platform: in Aristotle, the organon is the set of tools of thought. The platform helps one learner study any subject on a computer and on a phone.
An AI agent of any vendor collects the corpus, writes the learning path and the learning items, and reads the records through an HTTP API.
The platform runs every study session without the agent and without a language model.

The **plugin kit** is a main part of the design.
The platform cannot know in advance which tools a subject needs: a circuit board for electronics, an interpreter for code, a chess board, a music score.
So the platform gives agents the building blocks: plugin contracts, a template per plugin kind, an offline test tool and an install operation in the API.
An agent builds the tool that the learner wants, proves it offline, and installs it for one learning path.

## Documents

| Document | Content |
|---|---|
| [context-and-containers.md](context-and-containers.md) | C4 level 1 (system context) and level 2 (containers) |
| [components-and-allocation.md](components-and-allocation.md) | Components (`CMP_*`) and the allocation of each system requirement |
| [plugin-architecture.md](plugin-architecture.md) | Plugin kinds, contracts, isolation, versioning, the plugin kit, the agent workflow and two worked examples |
| [data-model.md](data-model.md) | Subjects, corpus, paths, items, inputs, schedules and plugins in the database |
| [corpus-pipeline.md](corpus-pipeline.md) | From a raw source to units, passages, search and unit cards |
| [agent-api.md](agent-api.md) | The HTTP API that the agent uses |
| [learning-engine.md](learning-engine.md) | Scheduling, recall, sessions and grading |
| [plan-and-time.md](plan-and-time.md) | Time target, active time, roadmap and deadline |
| [web-interface.md](web-interface.md) | The sections of the web interface, rendering and the phone layout |
| [speech-and-audio.md](speech-and-audio.md) | Local text-to-speech and local transcription |
| [deployment-and-access.md](deployment-and-access.md) | Install, start, local data and phone access over a private network |
| [migration.md](migration.md) | How the existing installation and its data keep working during the change |
| [implementation-slices.md](implementation-slices.md) | Ordered, independently shippable slices |

Decision records are in [../decisions/](../decisions/README.md).

## Overview

```mermaid
flowchart TB
    learner[Learner: computer or phone browser] --> web[Web interface]
    agent[Agent of any vendor] --> api[HTTP API with OpenAPI]
    web --> api
    api --> services[Platform services: corpus, paths, items, engine, planner, records]
    services --> host[Plugin host]
    host --> plugins[Plugins: item types, tools, code runners, renderers, ingestors, audio graders]
    services --> store[(Subject database and files)]
    kit[Plugin kit: templates, contracts, offline test tool] --> plugins
    agent --> kit
```

## Principles

1. **Subject-agnostic core.** No rule, term or file of one subject is in the core. A subject brings its corpus, its paths and its plugins.
2. **Plugins extend, the core stays small.** A new kind of practice is a plugin on a published contract. It needs no change to the core.
3. **The agent builds, the platform verifies.** The agent writes paths, items, cards and plugins. The platform validates each against a schema or a contract, and returns typed errors.
4. **No language model in a session.** The platform has no LLM client ([decision 0010](../decisions/0010-optional-later-agent-grade.md)). The agent works through the API, before or after a session.
5. **Every claim traces to the source.** Items and unit cards cite passages with a quote. The platform checks each quote.
6. **Every number comes from rows.** Each value on screen is a count, a ratio or a model output from stored records.
7. **Pure functions for rules.** Scheduling, planning and grading rules are pure functions with unit tests.
8. **Local first.** Data stays in files on the computer of the learner. The server listens on the loopback address. The phone reaches it through a private network.
9. **Source files are never changed.** The raw corpus is read only.
10. **The existing installation keeps working.** The new code grows next to the current code ([migration.md](migration.md)).

## Terms

The terms source, corpus, unit, leaf unit, passage, unit card, learning item, item type, plugin, rubric, self-grade, agent grade, learning path and input have the meaning in the [glossary](../requirements/system-requirements.md#glossary).

| Term | Meaning in this architecture |
|---|---|
| Subject | One area of study with one corpus and one or more learning paths. One subject has one database. |
| Plugin kind | One of six contracts: item type, tool, code runner, renderer, ingestor, audio grader. |
| Contract | The versioned set of schemas, messages and rules that a plugin of one kind must satisfy. |
| Frame host | The part of the web interface that runs browser plugin code in a sandboxed frame. |
| Plugin worker | A separate process that runs the server code of one plugin. |
| Prepared session | A session that the platform builds ahead of time and stores: its items, their order and their media. |
| Existing installation | The current code (`pscpp/`, `painel/`, `scripts/`) and its data, which stay in use during the change. |

## Superseded documents

| Document | State |
|---|---|
| `learning-path-blueprint.md` | Removed. A learning path is a JSON document that the agent writes through the API ([decision 0011](../decisions/0011-path-as-json-document-through-the-api.md)). |
| `extension-and-tools.md` | Removed. Replaced by [plugin-architecture.md](plugin-architecture.md) and [agent-api.md](agent-api.md). |
| `study-plan.md` | Removed. Replaced by [plan-and-time.md](plan-and-time.md). |
| `domain-model.md` | Renamed and rewritten as [data-model.md](data-model.md). |
| `pscpp-mapping-and-migration.md` | Renamed and rewritten as [migration.md](migration.md). |
| `../plataforma/ARQUITETURA.md`, `../plataforma/MODELO_dados.md`, `../plataforma/ROADMAP_cards.md`, `../plataforma/ROADMAP_maturidade.md`, `../plataforma/wireframe.html` | Superseded for the target design. They describe the existing installation and stay as its record. |
