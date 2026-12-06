# 0019. Keep FastAPI and plain JavaScript modules without a build step

Status: proposed. Date: 2026-12-06.

The screen design step (slice 0 of [implementation-slices.md](../architecture/implementation-slices.md)) may revisit this decision before slice 1.

Satisfies: `SYS_STUDY_PhoneLayout`, `SYS_STUDY_RichText`, `SYS_STUDY_WideBlocks`, `SYS_STUDY_SessionStart`, `SYS_STUDY_SingleCommandStart`.

## Context

The existing installation uses FastAPI, Uvicorn and a plain JavaScript interface without a build step. It works on the computer and on the phone.
The new interface needs more sections, a frame host and rendering of math and code.

## Decision

- Keep Python 3.12, FastAPI, Uvicorn and Pydantic on the server.
- Write the interface as plain ES modules, one per section, with no build step and no Node.js at install.
- Put the libraries in the repository: markdown-it, KaTeX, highlight.js, CodeMirror 6 (for the code view), model-viewer.
- Move the parts of the existing interface (reader, recorder, playback bar, review cards) into the new modules section by section.

## Alternatives

- **A framework with a build step (React, Svelte, Vue).** Better structure for a large interface, but Node.js at install and a build for each change. The interface is not large enough to need it.
- **Server-rendered pages with HTMX.** Little JavaScript, but the frame host and the recorder need client code anyway.

## Consequences

- Install stays one Python install.
- Each section is a small module with its own tests in a headless browser.
