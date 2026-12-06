# Context and containers

This document gives the C4 level 1 (system context) and level 2 (containers) views.
Level 3 is in [components-and-allocation.md](components-and-allocation.md).

## 1. System context (C4 level 1)

```mermaid
flowchart TB
    learner[Learner: studies on a computer and a phone]
    agent[Agent: an AI agent of any vendor, on the computer of the learner]
    platform[Study platform: server, web interface, API, plugins, local data]
    web[Sources on the web: books, PDFs, audio, courses, videos]
    tailnet[Private network: Tailscale]
    learner -->|studies, gives input, sees progress| platform
    learner -->|asks for paths, material and tools| agent
    agent -->|HTTP API: corpus, paths, items, plugins, records| platform
    platform -->|downloads sources on request of the agent| web
    learner -->|phone browser| tailnet
    tailnet -->|HTTPS to the loopback server| platform
```

| Actor or system | Role | Interface |
|---|---|---|
| Learner | Studies, gives input, sets the goal, the deadline and the time target, chooses the active path | Web interface in a browser |
| Agent | Collects the corpus, structures it, writes unit cards, paths, items and narration, builds and installs plugins, reads records, writes optional agent grades | HTTP API, OpenAPI description, agent guide, plugin kit |
| Study platform | Stores, structures, schedules, runs sessions, grades, records and adapts | This architecture |
| Sources on the web | Origin of sources | HTTP downloads and media downloads |
| Private network | Gives the phone access to the computer | `tailscale serve` in front of the loopback server |

The platform calls no language model and no cloud service during a study session.
It goes to the web only to download a source that the agent asks for, and to download a model file at install.

## 2. Containers (C4 level 2)

```mermaid
flowchart TB
    subgraph browser[Browser on the computer or the phone]
        ui[Web interface: sections, rendering, recorder]
        frames[Frame host: sandboxed frames for plugin views, tools, code runners and renderers]
        ui --> frames
    end
    subgraph computer[Computer of the learner]
        server[Platform server: Python, FastAPI, operation registry, services]
        jobs[Job runner: ingest, index, transcription, speech, session prebuild, parameter fit]
        workers[Plugin workers: one process per server plugin]
        db[(Subject database: SQLite, one file per subject)]
        files[(Subject files: raw corpus, figures, inputs, speech audio)]
        plugindir[(Plugin folder: installed plugins and versions)]
        models[(Model files: embeddings, whisper, text-to-speech)]
        kit[Plugin kit: templates, contract documents, offline test tool]
        cli[Command line: start, plugin check, same operations as the API]
        server --> jobs
        server --> workers
        server --> db
        server --> files
        jobs --> db
        jobs --> files
        jobs --> models
        workers --> plugindir
        cli --> server
        kit --> plugindir
    end
    ui -->|HTTP JSON on 127.0.0.1 or through Tailscale| server
    frames -->|plugin assets only, no API access| server
    agent[Agent] -->|HTTP JSON| server
    agent -->|runs the offline test tool| kit
```

| Container | Technology | Responsibility | Main decisions |
|---|---|---|---|
| Web interface | HTML, CSS and JavaScript modules without a build step, served by the server | Sections of the [concept of operations](../concept/concept-of-operations.md#2-section-map), rendering of Markdown, recorder, phone layout | [0019](../decisions/0019-web-stack.md) |
| Frame host | Sandboxed `iframe` elements and a message protocol | Runs browser plugin code apart from the page: item views, tools, code runners, renderers | [0016](../decisions/0016-plugin-isolation.md), [0017](../decisions/0017-code-runs-in-the-browser.md) |
| Platform server | Python 3.12, FastAPI, Uvicorn, Pydantic | Operation registry, HTTP API and OpenAPI, services, plugin host | [0012](../decisions/0012-http-api-from-one-operation-registry.md) |
| Job runner | Threads and processes in the server, with a job table | Long work: ingest, index, transcription, speech, session prebuild, parameter fit | [0014](../decisions/0014-structure-first-hybrid-retrieval.md), [0018](../decisions/0018-local-text-to-speech.md) |
| Plugin workers | One Python process per server plugin, JSON lines on standard input and output | Runs ingestors, grade functions with code, audio graders | [0016](../decisions/0016-plugin-isolation.md) |
| Subject database | SQLite in WAL mode, one file per subject, numbered migrations | All records of one subject | [0013](../decisions/0013-one-database-per-subject.md) |
| Subject files | Folders next to the database | Raw corpus, extracted figures, input files, generated speech | [0013](../decisions/0013-one-database-per-subject.md) |
| Plugin folder | Folders with a manifest, one per plugin version | Installed plugins | [0015](../decisions/0015-plugin-contracts-and-kit.md) |
| Model files | Local files downloaded at install | Embedding model, whisper model, text-to-speech model | [0014](../decisions/0014-structure-first-hybrid-retrieval.md), [0018](../decisions/0018-local-text-to-speech.md) |
| Plugin kit | Folder `plugin-kit/` in the repository, and the `organon plugin` commands | Templates, contract documents, offline test tool | [0015](../decisions/0015-plugin-contracts-and-kit.md) |
| Command line | `organon` command from the same operation registry | Start, plugin check, and every API operation for scripts | [0012](../decisions/0012-http-api-from-one-operation-registry.md) |

## 3. Main flows

### 3.1 The agent sets up a path

```mermaid
sequenceDiagram
    participant A as Agent
    participant S as Platform server
    participant J as Job runner
    participant D as Subject database
    A->>S: add_source (URL or file)
    S->>J: ingest job
    J->>D: source, units, passages, index
    A->>S: get_ingest_report, edit_structure
    A->>S: get_outline, get_unit
    A->>S: put_unit_card (citations)
    S->>D: card, after each quote is verified
    A->>S: put_path (JSON document)
    A->>S: add_items (citations)
    S->>J: speech and session prebuild jobs
```

### 3.2 The learner studies on the phone

```mermaid
sequenceDiagram
    participant P as Phone browser
    participant T as Tailscale serve
    participant S as Platform server
    participant F as Frame host
    P->>T: open the Today section
    T->>S: GET prepared session
    S-->>P: session with items and media links
    P->>F: show an item view in a sandboxed frame
    F-->>P: input of the learner
    P->>S: submit input
    S->>S: grade, store, schedule
    S-->>P: feedback and next item
```

### 3.3 The agent builds and installs a plugin

```mermaid
sequenceDiagram
    participant A as Agent
    participant K as Plugin kit
    participant S as Platform server
    A->>K: organon plugin new --kind tool
    A->>A: write the plugin from the template
    A->>K: organon plugin check (offline)
    K-->>A: report: each check passed or failed
    A->>S: install_plugin (folder or archive)
    S->>S: same checks as the kit
    A->>S: enable_plugin for one path
    A->>S: add_items of the new item type
```
