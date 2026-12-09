# Organon: development roadmap

Status: proposal for review. Date: 2026-12-06.

This roadmap turns the 18 [implementation slices](../architecture/implementation-slices.md) (slice 0, the screen design, and slices 1 to 17) into 53 development steps.
Each step has one file in [steps/](steps/). The file gives all that a low-budget implementer agent needs, with no other context: the goal, the architecture part, the interfaces, the pinned libraries, the files, the tests and the VALs.
An independent verifier agent accepts or rejects each step with the [verification protocol](verification-protocol.md).
The [trace check](trace-check.md) shows that each system requirement has at least one step and at least one VAL.

The project name is Organon ([decision 0023](../decisions/0023-name-organon-and-apache-license.md)). The package and the command are `organon`. Requirement ids keep their prefix `SYS_STUDY_` and `VAL_STUDY_`.

## 1. How the steps come from the slices

| Rule | Application |
|---|---|
| Split a slice when its parts can be built and verified apart | Slice 1 becomes S01A to S01D. Slice 2 becomes S02A to S02E. Most slices split into a server part and a browser part |
| Merge parts only when they cannot be verified apart | The operation registry, the OpenAPI description and the error shape stay in one step (S01A), because each one is verified through the others |
| The screen design and the app shell come first for each UI step | Each step with a browser part depends on S01B, and S01B depends on D0. The dependency is direct or through other steps |
| The plugin kit comes before each practice feature | S02A to S02E come before S13A, S14A to S14D and S16A |
| The verification kit comes first | F0 builds `tools/verify/` and the fixture corpus. Every VAL uses them |
| A step can move earlier than its slice when its inputs exist | S08A (private network guard), S11B (parameter fit), S13A (Python runner), S14A (numeric and symbolic items), S14D (circuit board) and S15B (renderer plugins) start before the slices around them |

## 2. Learner decisions in this roadmap

| Decision of 2026-12-06 | Record | Steps that build it |
|---|---|---|
| A plugin with a server part needs a confirmation in the web interface before it can be enabled | [0016](../decisions/0016-plugin-isolation.md) | S02D (state, `confirm_plugin`, the confirmation view, VALs) and every later plugin step with a server part (S03C, S03D, S04A, S14D, S15A, S16A) |
| Docling, the FSRS optimizer and PyTorch install only when a subject needs them | [0024](../decisions/0024-large-packages-on-demand.md) | S01A (extras in `pyproject.toml`), S11B (`optimizer_not_installed`), S15A (`extra_not_installed`, extraction test only with the extra) |
| The existing subject keeps its current agenda until the learner asks to move it to the FSRS unit recall | [0004](../decisions/0004-evolve-in-place-with-views.md) | S01C (no unit schedule rows for it), S09B (`start_unit_recall` with the confirmation of the learner), S17A and S17B (the switch and the copy do not move it) |
| The switch date | Open | S17A has no date; the learner runs it |

The built-in plugins with a server part (the ingestors) come with the platform, not from an agent. They are registered as `confirmed` by the install of the platform.

## 3. Dependency graph

The graph goes from top to bottom. Each box is a step; each arrow is "must be merged before". S17A depends on every step of waves 2 to 12; the graph shows this as one arrow from wave 12.

```mermaid
flowchart TB
    subgraph w0["Wave 0: Prepare"]
        direction TB
        D0["D0 screen-design"]
        F0["F0 verification-kit"]
    end
    subgraph w1["Wave 1: Foundation"]
        direction TB
        S01A["S01A server-foundation"]
    end
    subgraph w2["Wave 2: Shell, kit and intake"]
        direction TB
        S01B["S01B app-shell"]
        S01C["S01C legacy-views"]
        S01D["S01D trace-test"]
        S02A["S02A plugin-contracts-and-kit"]
        S03A["S03A source-intake"]
        S08A["S08A private-network-guard"]
    end
    subgraph w3["Wave 3: Plugin platform"]
        direction TB
        S02B["S02B grade-library"]
        S02C["S02C frame-host"]
        S02D["S02D plugin-host"]
        S07C["S07C render-pipeline"]
    end
    subgraph w4["Wave 4: Corpus core and early plugins"]
        direction TB
        S02E["S02E builtin-item-types"]
        S03B["S03B ingest-pipeline"]
        S07A["S07A scheduler"]
        S13A["S13A python-wasm-runner"]
        S15B["S15B renderer-plugins"]
    end
    subgraph w5["Wave 5: Corpus, search and paths"]
        direction TB
        S03C["S03C pdf-ingestor"]
        S03D["S03D document-ingestors"]
        S03E["S03E corpus-section"]
        S04A["S04A media-ingestor"]
        S05A["S05A index-and-search"]
        S05B["S05B citations-and-unit-cards"]
        S06A["S06A path-service"]
        S14A["S14A numeric-symbolic-items"]
        S14D["S14D circuit-board-tool"]
    end
    subgraph w6["Wave 6: Item bank"]
        direction TB
        S04B["S04B watch-section"]
        S06B["S06B item-bank"]
        S15A["S15A docling-formulas-figures"]
    end
    subgraph w7["Wave 7: Sessions"]
        direction TB
        S06C["S06C path-and-source-views"]
        S07B["S07B sessions-and-grading"]
    end
    subgraph w8["Wave 8: Study views and inputs"]
        direction TB
        S07D["S07D study-views"]
        S08B["S08B speech"]
        S09A["S09A inputs-and-flags"]
        S10A["S10A time-tracker"]
        S11B["S11B parameter-fit"]
    end
    subgraph w9["Wave 9: Recall, progress values and practice items"]
        direction TB
        S08C["S08C listen-section"]
        S09B["S09B unit-recall"]
        S10B["S10B progress-values"]
        S13B["S13B code-exercise"]
        S14B["S14B structured-items"]
        S14C["S14C variants-groups-media"]
    end
    subgraph w10["Wave 10: Input views, planner and agent records"]
        direction TB
        S09C["S09C input-views"]
        S10C["S10C progress-views"]
        S11A["S11A planner"]
        S12A["S12A agent-records"]
    end
    subgraph w11["Wave 11: Tracking, rubrics and practice tasks"]
        direction TB
        S11C["S11C plan-section"]
        S13C["S13C rubrics-files-agent-grade"]
        S14E["S14E practice-tasks"]
    end
    subgraph w12["Wave 12: Audio grader"]
        direction TB
        S16A["S16A audio-grader-host"]
    end
    subgraph w13["Wave 13: Switch"]
        direction TB
        S17A["S17A switch"]
    end
    subgraph w14["Wave 14: Storage copy"]
        direction TB
        S17B["S17B phase-c-copy"]
    end
    F0 --> S01A
    D0 --> S01B
    S01A --> S01B
    S01A --> S01C
    S01A --> S01D
    S01A --> S02A
    S02A --> S02B
    S02A --> S02C
    S01B --> S02C
    S02A --> S02D
    S01B --> S02D
    S02B --> S02E
    S02C --> S02E
    S02D --> S02E
    S01A --> S03A
    S03A --> S03B
    S02D --> S03B
    S03B --> S03C
    S03B --> S03D
    S03B --> S03E
    S01B --> S03E
    S03B --> S04A
    S04A --> S04B
    S01B --> S04B
    S03B --> S05A
    S03B --> S05B
    S03B --> S06A
    S06A --> S06B
    S05B --> S06B
    S02E --> S06B
    S06B --> S06C
    S07C --> S06C
    S02B --> S07A
    S07A --> S07B
    S06B --> S07B
    S01B --> S07C
    S07B --> S07D
    S07C --> S07D
    S02C --> S07D
    S01A --> S08A
    S07B --> S08B
    S08B --> S08C
    S07D --> S08C
    S07B --> S09A
    S09A --> S09B
    S04A --> S09B
    S07A --> S09B
    S01C --> S09B
    S09B --> S09C
    S07D --> S09C
    S07B --> S10A
    S09A --> S10B
    S07A --> S10B
    S10A --> S10C
    S10B --> S10C
    S07D --> S10C
    S10A --> S11A
    S09B --> S11A
    S07A --> S11B
    S07B --> S11B
    S11A --> S11C
    S10C --> S11C
    S09A --> S12A
    S10B --> S12A
    S10A --> S12A
    S02C --> S13A
    S13A --> S13B
    S02E --> S13B
    S07D --> S13B
    S09C --> S13C
    S12A --> S13C
    S13B --> S13C
    S02E --> S14A
    S07B --> S14B
    S02E --> S14B
    S07D --> S14B
    S07B --> S14C
    S07C --> S14C
    S07D --> S14C
    S14A --> S14C
    S02E --> S14D
    S09A --> S14E
    S10C --> S14E
    S03C --> S15A
    S07C --> S15B
    S02C --> S15B
    S02D --> S15B
    S09C --> S16A
    S13C --> S16A
    S17A --> S17B
    w12 --> S17A
```

## 4. Waves of parallel work

A wave is a set of steps whose dependencies are all in earlier waves. All steps of one wave can run at the same time, each on its own branch.
A step can start as soon as its own dependencies are merged; it does not need to wait for the full earlier wave.

| Wave | Name | Steps |
|---|---|---|
| 0 | Prepare | D0, F0 |
| 1 | Foundation | S01A |
| 2 | Shell, kit and intake | S01B, S01C, S01D, S02A, S03A, S08A |
| 3 | Plugin platform | S02B, S02C, S02D, S07C |
| 4 | Corpus core and early plugins | S02E, S03B, S07A, S13A, S15B |
| 5 | Corpus, search and paths | S03C, S03D, S03E, S04A, S05A, S05B, S06A, S14A, S14D |
| 6 | Item bank | S04B, S06B, S15A |
| 7 | Sessions | S06C, S07B |
| 8 | Study views and inputs | S07D, S08B, S09A, S10A, S11B |
| 9 | Recall, progress values and practice items | S08C, S09B, S10B, S13B, S14B, S14C |
| 10 | Input views, planner and agent records | S09C, S10C, S11A, S12A |
| 11 | Tracking, rubrics and practice tasks | S11C, S13C, S14E |
| 12 | Audio grader | S16A |
| 13 | Switch | S17A |
| 14 | Storage copy | S17B |

## 5. Steps

Model class: a **low-budget implementer** is enough when the step file fixes each interface and each rule. A **strong model** is needed when the step sets a contract that many later steps use, or when it has a hard algorithm or a security boundary.
Size: **S** is up to about 400 changed lines, **M** up to about 1,200, **L** more than that.

| Step | Name | Wave | Depends on | Can run in parallel with | Model class | Size | Slice |
|---|---|---|---|---|---|---|---|
| [D0](steps/D0-screen-design.md) | Screen design: mockups and design system | 0 | none | F0 | Strong model: The learner must approve the design; taste and consistency need a strong model | M | 0 |
| [F0](steps/F0-verification-kit.md) | Verification kit and fixture corpus | 0 | none | D0 | Low-budget implementer: Fixed tool specification and fixed fixture files | M | none |
| [S01A](steps/S01A-server-foundation.md) | Server foundation: package, start, store, operation registry, jobs | 1 | F0 | none | Strong model: Every later step builds on its contracts | L | 1 |
| [S01B](steps/S01B-app-shell.md) | App shell from the approved design | 2 | D0, S01A | S01C, S01D, S02A, S03A, S08A | Low-budget implementer: The mockups and the tokens give each choice | M | 1 |
| [S01C](steps/S01C-legacy-views.md) | Existing database as a subject, read through views (phase A) | 2 | S01A | S01B, S01D, S02A, S03A, S08A | Strong model: It reads Portuguese legacy tables and must not change them | M | 1 |
| [S01D](steps/S01D-trace-test.md) | Requirement trace test | 2 | S01A | S01B, S01C, S02A, S03A, S08A | Low-budget implementer: Parsing of three Markdown tables | S | 1 |
| [S02A](steps/S02A-plugin-contracts-and-kit.md) | Plugin contracts v1, templates and the kit commands | 2 | S01A | S01B, S01C, S01D, S03A, S08A | Strong model: The contracts are the base of every plugin | L | 2 |
| [S02B](steps/S02B-grade-library.md) | Grade library and score-to-rating map | 3 | S02A | S02C, S02D, S07C | Low-budget implementer: Pure functions with fixture tables | M | 2 |
| [S02C](steps/S02C-frame-host.md) | Frame host, sandbox, message protocol and kit frame checks | 3 | S02A, S01B | S02B, S02D, S07C | Strong model: Browser security boundary and a headless-browser test tool | L | 2 |
| [S02D](steps/S02D-plugin-host.md) | Plugin host: install, confirmation, enable per path, catalog, plugin workers | 3 | S02A, S01B | S02B, S02C, S07C | Strong model: Process isolation and install rules | L | 2 |
| [S02E](steps/S02E-builtin-item-types.md) | Item types flashcard, choice and typed-answer on the contract | 4 | S02B, S02C, S02D | S03B, S07A, S13A, S15B | Low-budget implementer: Three small plugins from the kit template | M | 2 |
| [S03A](steps/S03A-source-intake.md) | Source intake: download, import, raw corpus, origin | 2 | S01A | S01B, S01C, S01D, S02A, S08A | Low-budget implementer: File copy, hash and HTTP download | M | 3 |
| [S03B](steps/S03B-ingest-pipeline.md) | Ingest pipeline, structure, passages, edits, report, outline and unit read | 4 | S03A, S02D | S02E, S07A, S13A, S15B | Strong model: Stable ids and edit replay are subtle | L | 3 |
| [S03C](steps/S03C-pdf-ingestor.md) | PDF ingestor with OCR and layout mode | 5 | S03B | S03D, S03E, S04A, S05A, S05B, S06A, S14A, S14D | Low-budget implementer: Reuse of scripts/ingest.py behind the ingestor contract | M | 3 |
| [S03D](steps/S03D-document-ingestors.md) | PPTX, EPUB and HTML ingestors | 5 | S03B | S03C, S03E, S04A, S05A, S05B, S06A, S14A, S14D | Low-budget implementer: Three small plugins with fixtures | M | 3 |
| [S03E](steps/S03E-corpus-section.md) | Corpus section | 5 | S03B, S01B | S03C, S03D, S04A, S05A, S05B, S06A, S14A, S14D | Low-budget implementer: One list view and one tree view | S | 3 |
| [S04A](steps/S04A-media-ingestor.md) | Media ingestor: transcription, chapters, topic cuts, media download | 5 | S03B | S03C, S03D, S03E, S05A, S05B, S06A, S14A, S14D | Low-budget implementer: Reuse of pscpp/audio.py and pscpp/trechos.py | M | 4 |
| [S04B](steps/S04B-watch-section.md) | Watch section | 6 | S04A, S01B | S06B, S15A | Low-budget implementer: One media player view | S | 4 |
| [S05A](steps/S05A-index-and-search.md) | Retrieval test, index, search and related units | 5 | S03B | S03C, S03D, S03E, S04A, S05B, S06A, S14A, S14D | Strong model: Model choice from a measured test | L | 5 |
| [S05B](steps/S05B-citations-and-unit-cards.md) | Citation check and unit cards | 5 | S03B | S03C, S03D, S03E, S04A, S05A, S06A, S14A, S14D | Low-budget implementer: Text normalization and one table | S | 5 |
| [S06A](steps/S06A-path-service.md) | Path schema, path versions, goal, deadline, time target, settings, active path | 5 | S03B | S03C, S03D, S03E, S04A, S05A, S05B, S14A, S14D | Low-budget implementer: JSON Schema and version rows | M | 6 |
| [S06B](steps/S06B-item-bank.md) | Item bank: add items with citations, versions, narration text, source link | 6 | S06A, S05B, S02E | S04B, S15A | Low-budget implementer: Validation against the catalog and the citation check | M | 6 |
| [S06C](steps/S06C-path-and-source-views.md) | Path setup section and source link view | 7 | S06B, S07C | S07B | Low-budget implementer: Two views over existing operations | M | 6 |
| [S07A](steps/S07A-scheduler.md) | Item scheduler: FSRS, retention, rating, deadline cap | 4 | S02B | S02E, S03B, S13A, S15B | Low-budget implementer: Thin layer on the fsrs library | M | 7 |
| [S07B](steps/S07B-sessions-and-grading.md) | Session builder, prepared sessions, submit and grade | 7 | S07A, S06B | S06C | Strong model: Many rules meet here: device, groups, relearning, grade, record | L | 7 |
| [S07C](steps/S07C-render-pipeline.md) | Render pipeline: Markdown, math, code, tables, wide blocks | 3 | S01B | S02B, S02C, S02D | Low-budget implementer: Vendored libraries and one module | M | 7 |
| [S07D](steps/S07D-study-views.md) | Today, Read, Review cards and the item view | 8 | S07B, S07C, S02C | S08B, S09A, S10A, S11B | Strong model: Start time budget and the session flow in the browser | L | 7 |
| [S08A](steps/S08A-private-network-guard.md) | Private network access: documentation and write guard | 2 | S01A | S01B, S01C, S01D, S02A, S03A | Low-budget implementer: One request check and one README part | S | 8 |
| [S08B](steps/S08B-speech.md) | Local text-to-speech, cache and speech ahead of sessions | 8 | S07B | S07D, S09A, S10A, S11B | Low-budget implementer: One engine class and one job | M | 8 |
| [S08C](steps/S08C-listen-section.md) | Listen section | 9 | S08B, S07D | S09B, S10B, S13B, S14B, S14C | Low-budget implementer: One player view | S | 8 |
| [S09A](steps/S09A-inputs-and-flags.md) | Written input, confidence, pretest, history, weak points and flags | 8 | S07B | S07D, S08B, S10A, S11B | Low-budget implementer: Queries and rows on the input record | M | 9 |
| [S09B](steps/S09B-unit-recall.md) | Unit recall: idea units, recall transcription, unit FSRS, opt-in for the existing subject | 9 | S09A, S04A, S07A, S01C | S08C, S10B, S13B, S14B, S14C | Low-budget implementer: Pure rating map and a transcription job | M | 9 |
| [S09C](steps/S09C-input-views.md) | Record recall, Write, Debate, History and flag views | 10 | S09B, S07D | S10C, S11A, S12A | Low-budget implementer: Views over existing operations | L | 9 |
| [S10A](steps/S10A-time-tracker.md) | Heartbeats, active time and time details | 8 | S07B | S07D, S08B, S09A, S11B | Low-budget implementer: One pure function and two operations | S | 10 |
| [S10B](steps/S10B-progress-values.md) | Score per week, predicted retention and calibration | 9 | S09A, S07A | S08C, S09B, S13B, S14B, S14C | Low-budget implementer: SQL queries with fixture rows | M | 10 |
| [S10C](steps/S10C-progress-views.md) | Progress section and time details view | 10 | S10A, S10B, S07D | S09C, S11A, S12A | Low-budget implementer: Charts over existing operations | M | 10 |
| [S11A](steps/S11A-planner.md) | Planner: estimates, simulation, retention, new work, backlog, balance, deadline need | 10 | S10A, S09B | S09C, S10C, S12A | Strong model: Simulation and search over retention values | L | 11 |
| [S11B](steps/S11B-parameter-fit.md) | FSRS parameter fit per subject | 8 | S07A, S07B | S07D, S08B, S09A, S10A | Low-budget implementer: One job around the fsrs optimizer | S | 11 |
| [S11C](steps/S11C-plan-section.md) | Plan section: roadmap and deadline warning | 11 | S11A, S10C | S13C, S14E | Low-budget implementer: One view over existing operations | M | 11 |
| [S12A](steps/S12A-agent-records.md) | Records for the agent and the agent guide | 10 | S09A, S10B, S10A | S09C, S10C, S11A | Low-budget implementer: Read operations and one Markdown guide | M | 12 |
| [S13A](steps/S13A-python-wasm-runner.md) | Python code runner plugin built with the kit | 4 | S02C | S02E, S03B, S07A, S15B | Strong model: Worker limits and Pyodide in a sandboxed frame | M | 13 |
| [S13B](steps/S13B-code-exercise.md) | Code exercise item type with the editor | 9 | S13A, S02E, S07D | S08C, S09B, S10B, S14B, S14C | Low-budget implementer: Plugin on two finished contracts | M | 13 |
| [S13C](steps/S13C-rubrics-files-agent-grade.md) | File inputs, rubrics, self-grade, review queue and agent grade | 11 | S09C, S12A, S13B | S11C, S14E | Low-budget implementer: Rows, one upload and two views | L | 13 |
| [S14A](steps/S14A-numeric-symbolic-items.md) | Numeric and symbolic item types | 5 | S02E | S03C, S03D, S03E, S04A, S05A, S05B, S06A, S14D | Low-budget implementer: Two plugins on recipes with Pint and SymPy | M | 14 |
| [S14B](steps/S14B-structured-items.md) | Steps, faded examples, Parsons, image regions and timed drills | 9 | S07B, S02E, S07D | S08C, S09B, S10B, S13B, S14C | Low-budget implementer: Plugins on finished recipes | L | 14 |
| [S14C](steps/S14C-variants-groups-media.md) | Template variants, skill groups and item media | 9 | S07B, S07C, S07D, S14A | S08C, S09B, S10B, S13B, S14B | Low-budget implementer: Session builder rules and render additions | M | 14 |
| [S14D](steps/S14D-circuit-board-tool.md) | Tool-task item type and the circuit board tool | 5 | S02E | S03C, S03D, S03E, S04A, S05A, S05B, S06A, S14A | Strong model: A DC solver shared by a frame and a worker | L | 14 |
| [S14E](steps/S14E-practice-tasks.md) | Practice tasks and metric series | 11 | S09A, S10C | S11C, S13C | Low-budget implementer: One item type, one table and one chart | M | 14 |
| [S15A](steps/S15A-docling-formulas-figures.md) | Docling ingestor, formulas and figures | 6 | S03C | S04B, S06B | Low-budget implementer: Plugin around Docling with fixtures | M | 15 |
| [S15B](steps/S15B-renderer-plugins.md) | Renderer plugins for fenced blocks | 4 | S07C, S02C, S02D | S02E, S03B, S07A, S13A | Low-budget implementer: Routing of fences to frames | S | 15 |
| [S16A](steps/S16A-audio-grader-host.md) | Audio grader host and the kit fixture grader | 12 | S09C, S13C | none | Low-budget implementer: Host on a finished contract | M | 16 |
| [S17A](steps/S17A-switch.md) | Switch the main port to the new interface | 13 | Every step of waves 2 to 12 | none | Low-budget implementer: One start file and a smoke run | S | 17 |
| [S17B](steps/S17B-phase-c-copy.md) | Phase C: copy the existing tables, with compatibility views | 14 | S17A | none | Strong model: Data migration on real daily-use data | L | 17 |

## 6. Workflow for each step

```mermaid
flowchart TB
    pick[Pick a step whose dependencies are merged] --> branch[Branch fm/organon-step-id from main]
    branch --> red[Write the named tests first; run them; they fail]
    red --> green[Write the code until the tests pass]
    green --> self[Run the VALs of the step file yourself]
    self --> pr[Open a PR to main]
    pr --> verify[Independent verifier runs the verification protocol]
    verify -->|PASS| merge[Merge]
    verify -->|FAIL| fix[Implementer fixes; verifier runs again from a clean clone]
    fix --> verify
```

1. The implementer reads only the step file, the files that it names, and sections 7 and 8 of this README.
2. The implementer writes each test of the step file before the code, and runs it red. The commit history shows the red test before the code that makes it green.
3. The implementer does not change a file that the step file lists under "Must not change".
4. The PR body lists the step id and the VAL ids.
5. The verifier follows the [verification protocol](verification-protocol.md). Only a PASS report lets the step merge.

## 7. Shared conventions

### 7.1 Repository layout

The new code grows next to the existing installation (`pscpp/`, `painel/`, `scripts/`, `testes/`), which stays unchanged until S17.

```text
organon/                      the Python package
  __init__.py
  cli.py                      the organon command (Typer)
  settings.py                 environment and defaults
  clock.py                    the one source of time
  api/                        operation registry, routes, OpenAPI, errors
  store/                      subject database, migrations, backup, registry.json
    migrations/NNNN_name.sql
  jobs/                       job table and runner
  corpus/                     intake, ingest pipeline, structure, index, search, citations, cards
  paths/                      path schema, path service
  items/                      item bank, narration, flags
  plugins/                    plugin host, workers, contracts loader, install
  kit/                        offline test tool behind organon plugin
  engine/                     scheduler, session builder, grade service, recorder
  progress/                   progress values
  time/                       time tracker
  planner/                    planner
  speech/                     text-to-speech and transcription
  records/                    records for the agent
  legacy/                     views over the existing database (phase A) and the phase C copy
  web/static/                 the web interface: index.html, css/, js/, vendor/
plugin-kit/                   contracts, templates, harness, examples
plugins/builtin/<id>/         the built-in plugins (item types, ingestors, runner)
tests/
  unit/<area>/test_*.py
  integration/test_*.py
  e2e/test_*.py               Playwright tests of the implementer
  fixtures/corpus/            fixture corpus of F0 (protected)
tools/verify/                 verification kit of F0 (protected)
tools/fixtures/               fixture builders
AGENT_GUIDE.md                guide for agents (S12A)
```

`pytest.ini` gets `testpaths = testes tests`, so one `pytest` call runs the old and the new tests.

### 7.2 Code rules

| Rule | Detail |
|---|---|
| Names | Files and modules snake_case in Python, kebab-case in JavaScript and plugin ids; classes PascalCase; constants SCREAMING_SNAKE_CASE; English names ([decision 0005](../decisions/0005-english-for-code-and-docs.md)) |
| Types | Type hints on every function. Pydantic models for every operation input and output. `StrEnum` for each enumeration, with a `CHECK` constraint in SQL |
| Pure rules | Scheduling, grading, planning and time rules are pure functions with no database and no clock access; services pass the values in |
| Time | Only `organon.clock.now()` reads the time. It returns an aware `datetime` |
| Errors | Typed domain errors (`OrganonError` subclasses with a `code`), translated to HTTP at the API boundary only |
| History | Inputs and grades are never updated. A correction adds a row |
| SQL | Parameters only; no string building of values |
| Migrations | File `organon/store/migrations/NNNN_<name>.sql` with NNNN = slice × 100 + 10 × the letter position of the step (A = 0, B = 1, ...), for example S03B gives `0310`, S14E gives `1440`. S01A keeps `0001`. One file per step; a step that needs a second file uses NNNN + 1. So steps of one wave never take the same number. The existing database of S01C has its own track `L001` and up |
| No language model | No step adds a call to a language model ([decision 0010](../decisions/0010-optional-later-agent-grade.md)) |
| Network | Only `add_source` downloads and `organon setup` reach the network. The web interface loads only files from the server |
| Tests | Red first. Unit tests have no network and no server. Integration tests use `fastapi.testclient.TestClient` and a temporary `ORGANON_HOME` |

### 7.3 Pinned versions

Each step adds only the packages that it needs, with these exact versions, to `pyproject.toml` (S01A creates it). Packages of the existing `requirements.txt` keep their pins.

| Package | Version | First step | Decision |
|---|---|---|---|
| Python | 3.12 | S01A | [0019](../decisions/0019-web-stack.md) |
| fastapi | 0.165.1 | S01A | [0012](../decisions/0012-http-api-from-one-operation-registry.md) |
| uvicorn | 0.55.0 | S01A | 0012 |
| pydantic | 2.14.4 | S01A | 0012 |
| httpx | 0.29.0 | S01A | 0012 |
| typer | 0.27.3 | S01A | 0012 |
| python-multipart | 0.0.34 | S01A | 0012 |
| jsonschema | 4.26.0 | S02A | [0015](../decisions/0015-plugin-contracts-and-kit.md) |
| pytest | 9.2.0 | S01A | none |
| playwright | 1.65.3 | F0 | 0015 |
| pymupdf, pymupdf4llm, pymupdf_layout | 2.2 | S03C | [0014](../decisions/0014-structure-first-hybrid-retrieval.md) |
| rapidocr-onnxruntime | 1.4.4 | S03C | 0014 |
| python-pptx | 1.0.2 | S03D | 0014 |
| ebooklib | 0.21 | S03D | 0014 |
| trafilatura | 2.4.0 | S03D | 0014 |
| faster-whisper | 1.2.1 | S04A | [0018](../decisions/0018-local-text-to-speech.md) |
| av | 16.0.1 | S04A | 0018 (the pin protects faster-whisper) |
| yt-dlp | 2026.12.6 | S04A | 0014 |
| fastembed | 0.9.1 | S05A | 0014 |
| numpy | 2.5.5 | S05A | 0014 |
| fsrs | 6.3.4 | S07A | [0020](../decisions/0020-fsrs-for-items-and-units.md) |
| kokoro-onnx | 0.6.1 | S08B | 0018 |
| onnxruntime | 1.32.0 | S08B | 0018 |
| pint | 0.26.2 | S14A | 0015 |
| sympy | 1.14.0 | S14A | 0015 |
| docling | 2.156.0 (optional extra `docling`) | S15A | 0014 |
| torch | the version that `fsrs[optimizer]` 6.3.4 resolves (optional extra `optimizer`) | S11B | 0020 |

Browser libraries are files in `organon/web/static/vendor/` or in the plugin folder, with their license files. No step adds Node.js to the install ([decision 0019](../decisions/0019-web-stack.md)).

| Library | Version | First step |
|---|---|---|
| markdown-it | 15.0.3 | S07C |
| KaTeX | 0.19.1 | S07C |
| highlight.js | 11.12.0 | S07C |
| CodeMirror | 6.0.2 (`codemirror`), 6.44.2 (`@codemirror/view`), as one ESM bundle made once with esbuild 0.28.2 by `tools/vendor/build-codemirror.sh` | S13B |
| model-viewer | 4.4.0 | S14C |
| Pyodide | 314.0.8 | S13A |
| axe-core | 4.14.1 (verification kit only) | F0 |

### 7.4 Environment

| Variable | Default | Use |
|---|---|---|
| `ORGANON_HOME` | `~/.organon` | Data home ([deployment-and-access.md](../architecture/deployment-and-access.md)) |
| `ORGANON_PORT` | `8770` until the switch (S17A), then `8765` | Server port. The existing server keeps `8765` until S17A |
| `ORGANON_TEST_MODE` | unset | `1` adds the test operations of the [protocol §8](verification-protocol.md#8-test-operations) |
| `ORGANON_LEGACY_DB` | unset | Path of the existing database for S01C; tests use a fixture copy |
| `ORGANON_JOB_THREADS` | a third of the CPU cores, at least 1 | Job runner threads |
| `ORGANON_FSRS_MIN_REVIEWS` | `1000` | Minimum review count for the FSRS parameter fit and the `param_note` of `get_roadmap` |

## 8. API conventions for every step

| Topic | Rule |
|---|---|
| Route | Each operation is `POST /api/v1/<operation name>` with a JSON body that is the input model. The OpenAPI `operationId` is the operation name |
| Other routes | `GET /api/v1/health` gives `{"status": "ok"}`. `GET /api/v1/openapi.json`. `GET /media/<subject_id>/<path>` serves subject files with HTTP range requests. `GET /plugins/<id>/<version>/<file>` serves plugin files with the content security policy of S02C. `GET /` serves the web interface |
| Subject | Each operation on subject data takes `subject_id` in its body |
| Success | Status 200 and the output model |
| Input error | Status 422 and `{"errors": [{"field": "<dotted path with [n]>", "code": "<code>", "message": "<text>"}]}` |
| Domain error | Status 404 for `unknown_subject`, `unknown_source`, `unknown_unit`, `unknown_path`, `unknown_item`, `unknown_job`, `unknown_plugin`, `unknown_card`, `unknown_schema_version`; status 409 for `version_conflict`, `duplicate`, `plugin_not_confirmed`, `item_not_in_session`, `answer_after_submit`; status 422 for `citation_mismatch`, `citation_outside_unit`, `schema_violation`, `item_type_not_enabled`, `plugin_check_failed`, `not_leaf_unit`, `unit_not_in_path`, `unknown_passage`, `invalid_edit`, `no_ingestor_for_type`, `unreadable_file`, `extra_not_installed`, `reranker_not_installed`; status 502 for `media_download_failed`; status 403 for `origin_not_allowed` (a frame), `private_network_write` (S08A) and `confirmation_required_from_web` (S02D, S09B). Same `errors` shape. Each step that adds a code adds it to `organon/errors.py` |
| Path document errors | `field` is a JSON pointer, for example `/units/3` |
| Jobs | A long operation returns `{"job_id": ...}` with its other output. `get_job` gives `{"job_id", "kind", "state": "queued" or "running" or "done" or "failed", "progress": 0 to 1, "result", "error"}` |
| Paging | Lists take `limit` (default 50, maximum 500) and `cursor`; they return `next_cursor` (null at the end) |
| Time | ISO 8601 with offset |
| Command line | `organon api <operation> --json '<body>'` prints the same JSON as the HTTP call |

The core shapes that the seeds use are in the step files that own them: S01A (`create_subject`, `list_subjects`, `get_job`), S03A (`add_source`, `list_sources`), S03B (`get_outline`, `get_unit`), S06A (`put_path`, `set_active_path`), S06B (`add_items`), S07B (`get_today`, `submit_input`).

### 8.1 Interface ledger

Steps that run in parallel must agree on these shapes. The owner step defines each one in full; a consumer step uses it as written here. A change needs a change of this table in the same PR, and the verifier of the owner step checks it.

| Interface | Owner | Shape |
|---|---|---|
| `create_subject`, `list_subjects`, `get_job` | S01A | See [S01A §3.2](steps/S01A-server-foundation.md) |
| `add_source` | S03A | In: `{"subject_id", "url"?, "file_path"?, "type": "book" or "pdf" or "web" or "audio" or "video" or "course" or "slides" or "text", "language", "title", "ingestor"?, "parent_id"?, "license_note"?}`; exactly one of `url` and `file_path`. Out: `{"source_id", "job_id", "duplicate": bool}` |
| `list_sources` | S03A | Out: `{"sources": [{"source_id", "title", "type", "language", "origin_url", "origin_path", "entered_at", "sha256", "bytes", "license_note", "ingest_state": "queued" or "running" or "done" or "failed"}], "next_cursor"}` |
| `get_outline` | S03B | In: `{"subject_id", "source_id"?, "depth"?, "with_cards"?}`. Out: `{"units": [unit]}`; `unit` = `{"unit_id", "source_id", "parent_id", "ordinal", "title", "structure_origin", "locator_start", "locator_end", "words", "seconds", "minutes", "is_leaf", "card_summary"?, "children": [unit]}` |
| `get_unit` | S03B | In: `{"subject_id", "unit_id", "format": "text" or "passages"}`. Out: `{"unit_id", "title", "path": [titles from the root], "source": {"source_id", "title", "type", "origin_url", "origin_path", "entered_at", "sha256"}, "text", "passages": [{"passage_id", "ordinal", "text", "locator", "ocr"}], "figures": [{"figure_id", "url", "page", "region", "caption"}]}` |
| Locator | S03B | Document: `{"page": n, "page_label": "str", "char_start": n, "char_end": n}` (a passage over a page break has `"page_end"`). Media: `{"start_s": x, "end_s": y}`. EPUB: `{"spine": n, "char_start", "char_end"}`. HTML: `{"heading_path": [..], "char_start", "char_end"}`. Text: `{"line_start", "line_end"}` |
| Ingestor output (JSON lines) | S02A | `{"kind": "unit", "ref", "parent_ref", "ordinal", "title", "structure_origin", "locator_start", "locator_end"}`, `{"kind": "passage", "unit_ref", "ordinal", "text", "locator", "ocr"}`, `{"kind": "figure", "unit_ref", "file", "page", "region": [x0, y0, x1, y1], "caption"}`, `{"kind": "warning", "code", "message", "locator"}` |
| Worker protocol | S02A (`organon/plugins/worker_process.py`); S02D builds the pool on it | One JSON object per line. Request `{"id", "method", "params"}`; reply `{"id", "result"}` or `{"id", "error": {"code", "message"}}`. Methods: `health`, `ingest`, `grade`, `check`, `audio_grade`. The `ingest` params are `{raw_path, source, params, out_path}`; the worker writes the JSON lines to `out_path` and replies `{"lines": n, "ingestor_version"}`. The host call is `organon.plugins.workers.call(plugin_id, method, params, timeout_s)` and `PluginHost(settings).call_worker(plugin_id, version, method, params, timeout_s)`. Built-in plugins in `plugins/builtin/<id>/` are registered at start with the state `confirmed` |
| `install_plugin` | S02D | In: `{"source_path"}` (folder or `.zip` from `organon plugin pack`). Out: `{"plugin_id", "version", "kind", "state": "confirmed" or "awaiting_confirmation", "server_parts": [file paths], "report": {"checks": [{"id", "status", "message"}]}}`; failed checks give 422 `plugin_check_failed` with one `errors` entry per failed check (`field` = check id) |
| `confirm_plugin` | S02D | Web only. In: `{"plugin_id", "version", "decision": "confirm" or "reject"}`. Out: `{"state": "confirmed" or "rejected"}`. `confirm` first runs the worker checks; a failed check gives 422 `plugin_check_failed` and the state `rejected`. A request without the `Origin` of the server, or with the Tailscale identity headers, gets 403 `confirmation_required_from_web`. The view `#/paths/plugins` has `plugin-card-<id>-<version>`, `plugin-state-<id>-<version>` and `confirm-<id>-<version>` |
| `list_plugins` | S02D | Out: `{"plugins": [{"plugin_id", "version", "kind", "state", "server_parts", "license", "paths": [path ids], "title", "passed_checks": n}]}` |
| `enable_plugin`, `disable_plugin` | S02D | In: `{"subject_id", "path_id", "plugin_id", "major"}`. Out: `{"enabled": [{"plugin_id", "major"}]}`. Errors: `unknown_path`, `unknown_plugin`, `plugin_not_confirmed` (409) |
| `get_item_types` | S02D | In: `{"subject_id", "path_id"}`. Out: `{"item_types": [{"type": "<id>@<major>", "plugin_id", "version", "schemas": {"body", "answer", "input"}, "needs": {"devices", "services"}, "grade": {"recipe": str} or {"worker": true}, "thresholds": {"fail_below", "pass_at"}, "self_rated": bool, "view_url"}]}`. The core item types are enabled for each path at its creation |
| Grade library | S02B | `organon/engine/grade/recipes.py`: `grade(recipe: Recipe, params: dict, body: dict, answer: dict, given: dict) -> GradeResult`; `GradeResult(score: float, feedback: str, steps: list[StepScore] or None, criteria: list[CriterionLevel] or None)`. `organon/engine/grade/rating.py`: `score_to_rating(score, fail_below=0.5, pass_at=1.0) -> Literal[1, 2, 3]` |
| Frame host | S02C | `organon/web/static/js/frame-host.js`: `mountFrame(container, {src, contract, init}) -> Promise<FrameHandle>`; `FrameHandle`: `getState()`, `showFeedback(feedback)`, `onSubmit(fn)`, `onActivity(fn)`, `destroy()`. Messages of [plugin-architecture.md §3.2](../architecture/plugin-architecture.md) |
| `put_path`, `get_path`, `list_paths`, `set_active_path`, `update_path_settings`, `get_path_schema` | S06A | Path document of [agent-api.md §2.3](../architecture/agent-api.md), as in SEED_PATH. Out of `put_path`: `{"path_id", "version"}` |
| `add_items` | S06B | As in SEED_ITEMS. Out: `{"item_ids": [...]}`; a failed item gives 422 with `field` `items[i]...` and the code `citation_mismatch`, `schema_violation`, `item_type_not_enabled`, `unknown_unit` or `not_leaf_unit` |
| `get_item_source` | S06B | In: `{"subject_id", "item_id"}`. Out: `{"item_id", "unit": <get_unit output, format text>, "citations": [{"passage_id", "quote", "match_position"}]}` |
| Scheduler | S07A | `organon/engine/scheduler.py`: `review(card: CardState or None, rating: Literal[1, 2, 3, 4], now: datetime, retention: float, deadline: date or None) -> CardState`; `CardState(fsrs_json, due, stability, difficulty, reps, lapses, last_review)`; `retrievability(card, at) -> float` |
| `get_today` | S07B | In: `{"subject_id", "device": "phone" or "computer"}` (the active path). Out: `{"session_id", "prepared_id", "path_id", "items": [session_item], "tasks": [{"task_kind", "ref_id", "minutes"}]}`; `session_item` = `{"item_id", "type", "body", "view_url", "media": [], "context": "review" or "test" or "pretest" or "practice", "unit_id"}` |
| `get_session` | S07B | In: `{"subject_id", "session_id"}`. Out: same as `get_today` |
| `submit_input` | S07B | In: `{"subject_id", "session_id", "item_id", "context", "content": {}, "confidence"?: "sure" or "not_sure", "started_at", "seconds"}`. Out: `{"input_id", "grade": {"grader", "score", "rating", "feedback"}, "correct_answer", "source_link": {"item_id", "unit_id", "source_id"}, "requeued": bool, "next_item": session_item or null}` |
| `flag_item`, `list_flags`, `handle_flag` | S09A | `flag_item` in `{"subject_id", "item_id", "reason"}` out `{"flag_id"}`; `list_flags` in `{"subject_id", "path_id", "state": "open" or "handled"}` out `{"flags": [{"flag_id", "item_id", "reason", "flagged_at", "handled_at", "action", "note"}]}`; `handle_flag` in `{"subject_id", "flag_id", "action": "fixed" or "retired" or "kept", "note"}` |
| `get_input_history`, `get_weak_points` | S09A | History in `{"subject_id", "item_id"?, "unit_id"?}` out `{"inputs": [{"input_id", "item_id", "unit_id", "kind", "context", "content", "files": [], "at", "seconds", "confidence", "grades": [{"grader", "score", "rating", "steps", "criteria", "comment"}], "source_link"}]}`. Weak points in `{"subject_id", "path_id", "unit_id"?, "limit"?}` out `{"items": [{"item_id", "wrong", "answered"}]}` |
| `post_activity`, `get_time_details` | S10A | `post_activity` in `{"subject_id", "session_id"?, "kind": "input" or "scroll" or "playback" or "frame" or "visible"}` out `{"accepted": true}`; `get_time_details` in `{"subject_id", "path_id", "from", "to"}` out `{"days": [{"day", "target_minutes", "actual_minutes"}]}` |
| `get_progress` | S10B | In `{"subject_id", "path_id"}`. Out `{"parts": [{"part_id", "kind": "path" or "parent" or "unit", "title", "weeks": [{"week", "answered", "correct", "score"}], "retention_today", "retention_deadline", "calibration": {"sure": {"answered", "correct"}, "not_sure": {"answered", "correct"}}}]}` |
| `get_roadmap` | S11A | In `{"subject_id", "path_id"}`. Out `{"computed_at", "retention", "extra_minutes_next_retention", "days": [{"day", "available_minutes", "planned_minutes", "tasks": [{"task_kind", "ref_id", "unit_id", "minutes", "reason": {"item_type", ...}}]}], "deadline": null or {"date", "need_minutes", "actual_mean_minutes", "warning": bool}, "param_note": null or {"reason", "review_count", "install_command"}}` |
| `get_active` | S01B | In `{}`. Out `{"subject_id": str or null, "path_id": str or null}` |
| `register_legacy_subject`, `get_legacy_counts` | S01C | See S01C §3. The existing subject has the id `pscpp` and the path `pscpp-main`; the fixture builder is `tests/fixtures/legacy/build_legacy_db.py`. Phase A views whose names phase B also uses have the prefix `pa_` (`pa_grade`, `pa_item_flag`, `pa_plan_day`); a reader of the existing subject unions `pa_<name>` with `<name>`. The subject has `unit_recall.enabled = false` until `start_unit_recall` (S09B) |
| Media route | S03A | `GET /media/<subject_id>/<path>` with HTTP range requests; `<path>` is relative to the `files/` folder of the subject, so a raw file is `/media/<subject_id>/raw/<sha256>.<ext>`. `add_source` accepts `http://127.0.0.1` URLs only in test mode |
| `update_corpus_params`, `reingest_source` | S03B | `update_corpus_params` in `{"subject_id", "leaf_min_words"?, "leaf_max_words"?, "leaf_min_seconds"?, "leaf_max_seconds"?, "numbering_patterns"?}` out `{"params"}`; defaults 1000, 6000, 300, 1800, `[]`. `reingest_source` in `{"subject_id", "source_id", "ingestor"?}` out `{"job_id"}` |
| `get_media_span`, `save_media_position` | S04B | See S04B §3.1 |
| Transcriber | S04A | `organon/speech/transcriber.py`: `transcribe(path, language) -> list[Segment(start_s, end_s, text)]` |
| `get_unit_card` | S05B | Out `{"card_id", "unit_id", "summary", "key_terms", "prerequisites", "citations", "idea_units": [{"idea_unit_id", "text", "citations"}], "author", "written_at"}`. `unit_card.idea_units_json` = `[{"text", "citations": [{"passage_id", "quote"}]}]`. Citation check: `organon.corpus.citations.verify(...)` |
| `list_items`, `get_item`, `update_item`, `retire_item`, `put_narration` | S06B | See S06B §3. `add_items` items take the optional `template` (S14C) and `media` (S14C §3.3); session items then have `variant` and `media[].url` |
| `update_path_settings` | S06A | In `{"subject_id", "path_id", "deadline"?, "time_target"?, "voice"?}` |
| `render.js` | S07C | `renderMarkdown(source, options) -> HTMLElement`; S15B adds `options.renderers` |
| `get_answer`, `open_item`, `get_item_schedule` | S07B | `get_answer` in `{"subject_id", "session_id", "item_id"}` out `{"item_id", "answer", "source_link"}`, only for self-rated types, else 409 `answer_after_submit`. `open_item` in `{"subject_id", "item_id", "context": "test" or "practice", "device"}` out `{"session_id", "item": session_item}`. `get_item_schedule` in `{"subject_id", "item_id"}` out `{"due", "stability", "difficulty", "reps", "lapses", "last_review"}`. `fsrs_json` is `fsrs.Card.to_dict()` of fsrs 6.3.4 |
| `session_item` extras and input kinds | S07B, S09A | `session_item` also has `"self_rated": bool`. `get_today` and `get_session` also give `"pretest": [session_item]` (S09A); `items` never holds a pretest entry or an item with an open flag. `input.kind` is one of `answer`, `self_rating`, `summary`, `debate`, `recall`. For the contexts `test`, `pretest` and `practice`, `submit_input` takes any active item of the path |
| Core item inputs | S02E | `flashcard@1` `{"rating": 1 to 4}` (self-rated), `choice@1` `{"selected": [index]}`, `typed-answer@1` `{"text"}`. The choice view has one `role=radio` per option with the option text as its name, and a button "Check" |
| Item view test ids | S07D | `item-frame`, `show-answer`, `answer`, `rate-1` to `rate-4`, `feedback`, `grade-score`, `correct-answer`, `grader-feedback`, `source-link`, `requeued`, `next`, `session-done`; the first item has `data-ready="first-item"`. S09C adds `item-submit`, `item-flag`, `confidence-sure`, `confidence-not-sure`. `#/item/<item_id>?context=test` opens the item as a test |
| `submit_written` | S09A | See S09A §3 |
| Recall operations | S09B | `start_recall`, `upload_recall_audio` (multipart), `get_recall`, `finish_recall`, `list_due_recalls`, `get_unit_recall_state`, `start_unit_recall` (web only, same guard as `confirm_plugin`); see S09B §3 |
| `get_narration`, `list_narrations` | S08B | See S08B §3. S06B owns `put_narration` (the text); S08B adds the speech job that it starts |
| `fit_parameters`, `get_fsrs_params` | S11B | See S11B §3 |
| `get_subject_record`, `get_learner_record`, `get_records_since` | S12A | See S12A §3.2 |
| `get_item_tests` | S13B | In `{"subject_id", "item_id", "scope": "visible" or "all", "session_id"}`. Out `{"tests", "limits"}` |
| `upload_input_file`, `get_review_queue`, `put_agent_grade` | S13C | See S13C §3.1. Item type `kind_fields`: `accepts_files`, `host_submit` (S13C) and `audio_grader` (S16A) |
| `get_renderers` | S15B | In `{"subject_id", "path_id"}`. Out `{"renderers": [{"plugin_id", "version", "languages", "view_url"}]}` |
| Shell test ids | S01B | `nav`, `data-nav="<name>"`, `nav-more`, `offline-banner` |
| Web routes | S01B | Hash routes `#/today`, `#/read/<unit_id>`, `#/listen`, `#/watch/<unit_id>`, `#/review`, `#/recall/<unit_id>`, `#/write/<unit_id>`, `#/item/<item_id>`, `#/practice`, `#/progress`, `#/history/item/<item_id>`, `#/history/unit/<unit_id>`, `#/plan`, `#/plan/time` (S10C), `#/corpus`, `#/source/<item_id>`, `#/paths`, `#/paths/plugins`. Each section renders `<main data-section="<name>">`; each navigation link has `data-nav="<name>"`. Elements that VALs use have `data-testid` values named in the step files |

## 9. Step file template

Each file in [steps/](steps/) has these sections, in this order:

1. **Goal**: one paragraph; the `SYS_STUDY_` ids it delivers; the `VAL_STUDY_` scenarios it moves forward.
2. **Depends on**: the step ids, and what each one gives this step.
3. **Architecture slice**: the components, the interfaces and contracts it exposes or uses (module paths, operations with request and response shapes, tables, plugin contracts), and a "Must not change" list.
4. **Frameworks and libraries**: the pinned versions from §7.3 that it adds or uses.
5. **Files to create or change**: a tree.
6. **Tests to write first**: unit and integration tests by name, each with what it proves.
7. **VALs**: Gherkin scenarios `VAL_DEV_<step>_<n>`, each with a `covers:` line, the exact commands, and the pass condition.
8. **Out of scope**: what a later step does.
