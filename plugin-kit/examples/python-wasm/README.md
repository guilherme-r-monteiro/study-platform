# Example: python-wasm, a code runner

The runner is a built-in plugin. Its folder is [`plugins/builtin/python-wasm`](../../../plugins/builtin/python-wasm).
It was made with `organon plugin new --kind code-runner --id python-wasm` and follows the contract [`code-runner@1`](../../contracts/code-runner.md).

| Part | What it does |
|---|---|
| `plugin.json` | The manifest. `license` is `MPL-2.0`, the license of Pyodide. `kind_fields.languages` is `["python"]`. `kind_fields.limits` gives the largest limits that the host can send |
| `frame/index.html` | The frame page. It shows one status line |
| `frame/frame-client.js` | The message client of the kit (`plugin-kit/lib/frame-client.js`). It sends `ready`, `resize` and `result`, and gets `init`, `get_state` and `run` |
| `frame/main.js` | Keeps three spare workers loaded, gives each run a new worker, queues the runs, starts the time limit timer when the run reaches a loaded worker, and stops the worker when the run ends |
| `frame/runner-worker.js` | The worker source. The frame starts it from a Blob. It loads Pyodide and has the Python test driver: the files in `/work`, the memory hook, the output limit and one result per test |
| `frame/pyodide/` | The vendored Pyodide files. `tools/vendor/fetch-pyodide.sh` gets them and checks their SHA-256 |
| `LICENSE-pyodide.txt` | The license text of Pyodide |
| `fixtures/programs/` | One run message and its expected result for each runner check |

Check it with `organon plugin check plugins/builtin/python-wasm`. The six `runner.*` checks and the four `frame.*` checks run in Chromium.
See the folder README for the rules of time, memory, network, files and output.
