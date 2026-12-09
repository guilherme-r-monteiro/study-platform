# python-wasm: Python in the browser

The built-in code runner for Python, on the contract `code-runner@1`.
It runs the code of the learner with Pyodide 314.0.8 in a web worker inside the sandboxed plugin frame.

| Rule | Detail |
|---|---|
| Worker | The frame reads `frame/runner-worker.js` as text and starts a classic worker from a Blob, because a frame with an opaque origin cannot start a worker from a URL. The worker has the frame policy |
| Load | The worker replaces `importScripts` with a function that fails, because Pyodide refuses a classic worker where `importScripts` works. Then it imports `frame/pyodide/pyodide.mjs` with `import()` and loads Pyodide with the `indexURL` of `frame/pyodide/`. Each run gets a new worker. The frame loads three spare workers when the frame loads. A run takes a loaded spare, the frame starts to load a new spare at once, and the frame stops the used worker when the run ends. Three runs sent one after the other thus do not wait for a load. When a run comes and no spare is loaded, the frame sends `loading`, and the host adds 60 s, once, to its wait for `result` |
| Time | The frame starts a timer of `limits.time_ms` (at most 10000) when it gives the run to a loaded worker. When the timer ends, the frame stops the worker and sends `timed_out: true`. Each test without a result fails with the message `time limit` |
| Memory | Each test runs with `tracemalloc` and a `sys.settrace` line hook. The hook raises `MemoryError` when the traced memory is above `limits.memory_mb` (at most 256). A `MemoryError` from Python or a memory failure of the WebAssembly allocator gives `memory_exceeded: true` |
| Network | The frame policy allows `connect-src` only to the plugin folder. Python sockets do not exist in Pyodide. `micropip` is not loaded |
| Files | The virtual file system has only `/work/<run files>`. The working folder is `/work`. A file name that is absolute or has `..` is not written |
| Output | `stdout` and `stderr` are cut at `limits.output_kb` kilobytes (at most 64), with `[output cut]` at the end |
| Tests | For each test, the runner runs the entry file and then the test code in a new namespace. Before each test, the runner restores `builtins`, `sys.modules` and `sys.path` to their state after the load |
| Isolation | The driver runs in its own namespace, not in `__main__` or `builtins`. Each test runs in a new `__main__` module. The driver gets one test at a time and compiles the test code before the learner code runs. It keeps `exec` and `compile` from before the learner code. Learner code cannot import `js`, `pyodide`, `pyodide_js`, `_pyodide` or `_pyodide_core`. The worker keeps `postMessage` in a closure and removes it from the global scope. The worker takes only trusted `message` events, and it gives no JavaScript function to Python |

Limit: the isolation is for accidental interference only. It is not a security boundary against a learner who cheats on purpose. Learner code and the driver share one Python interpreter, so `gc` and frame inspection can still reach the driver during a run. Organon is a study tool for one user.

Limit: the memory hook runs at each line event. One large allocation that the WebAssembly memory can hold is found at the next line, not during the allocation.

Pyodide is licensed under MPL-2.0 (`LICENSE-pyodide.txt`). The files in `frame/pyodide/` are the unchanged files of the npm package `pyodide@314.0.8` that a run needs.
To get them again, run `tools/vendor/fetch-pyodide.sh`. The script checks each file against `tools/vendor/pyodide-314.0.8.sha256`.

Fixtures: `fixtures/programs/{correct,wrong,loop,memory,network,file}.json`.

Check the plugin with `organon plugin check plugins/builtin/python-wasm`.
