# 0017. Learner code runs in the browser with WebAssembly, never on the server

Status: proposed. Date: 2026-12-06.

Satisfies: `SYS_STUDY_CodeItem`, `SYS_STUDY_CodeSandbox`, `SYS_STUDY_TestFeedback`.

## Context

Code items run code that the learner writes. A server runner gives code execution to every page that reaches the port, and it needs operating-system isolation that differs on Windows, macOS and Linux.
The phone must run code items without a container.

## Decision

- A code runner is a browser plugin. It runs the code in a web worker inside its sandboxed frame, with WebAssembly runtimes such as Pyodide for Python.
- The runner frame has no network access. The learner code sees only the files of the run message, in a virtual file system.
- The runner sets a memory maximum. The host stops the worker at the time limit.
- Hidden tests go to the browser only at submit time. The learner can see them with the browser tools; this is accepted for self-study.
- The first runner, `python-wasm`, is built with the plugin kit as the proof of the code-runner contract.

## Alternatives

- **Server runner in containers (Piston, Judge0).** Many languages, but a container engine on the computer, no phone without the computer, and Judge0 is GPL-3.0.
- **Server runner in a plain process.** No isolation; rejected.

## Consequences

- Code items run on the phone and on the computer, with no server risk.
- Languages without a WebAssembly runtime need a new runner; a server runner would need a new decision.
