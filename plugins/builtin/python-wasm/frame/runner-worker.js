const PYTHON_DRIVER = String.raw`
import io
import json
import os
import shutil
import sys
import tracemalloc
import traceback

WORK = "/work"
CUT_TEXT = "\n[output cut]"
BYTES_PER_MB = 1024 * 1024
BYTES_PER_KB = 1024


class CappedText(io.TextIOBase):
    def __init__(self, limit_bytes):
        self.limit_bytes = limit_bytes
        self.parts = []
        self.size = 0
        self.cut = False

    def writable(self):
        return True

    def write(self, text):
        data = str(text).encode("utf-8", "replace")
        room = self.limit_bytes - self.size
        if len(data) > room:
            self.cut = True
        kept = data[: max(room, 0)]
        self.parts.append(kept)
        self.size += len(kept)
        return len(text)

    def text(self):
        body = b"".join(self.parts).decode("utf-8", "ignore")
        return body + CUT_TEXT if self.cut else body


class MemoryGuard:
    def __init__(self, limit_bytes):
        self.limit_bytes = limit_bytes
        self.exceeded = False

    def trace(self, frame, event, arg):
        if event == "line" and tracemalloc.get_traced_memory()[0] > self.limit_bytes:
            self.exceeded = True
            raise MemoryError("memory limit")
        return self.trace


def safe_name(name):
    parts = name.replace("\\", "/").split("/")
    return not name.startswith("/") and all(part not in ("", ".", "..") for part in parts)


def prepare_work(files):
    os.chdir("/")
    if os.path.exists(WORK):
        shutil.rmtree(WORK)
    os.makedirs(WORK)
    for name, text in files.items():
        if not safe_name(name):
            continue
        path = os.path.join(WORK, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)
    os.chdir(WORK)
    if WORK not in sys.path:
        sys.path.insert(0, WORK)


def forget_work_modules():
    for name, module in list(sys.modules.items()):
        if str(getattr(module, "__file__", "") or "").startswith(WORK + "/"):
            del sys.modules[name]


def failure_message(error):
    return "".join(traceback.format_exception_only(type(error), error)).strip()


def run_test(entry_path, entry_source, test, guard):
    namespace = {"__name__": "__main__", "__file__": entry_path}
    forget_work_modules()
    tracemalloc.start()
    sys.settrace(guard.trace)
    try:
        exec(compile(entry_source, entry_path, "exec"), namespace)
        exec(compile(test["code"], "<test " + test["name"] + ">", "exec"), namespace)
        return {"name": test["name"], "passed": True, "message": ""}
    except BaseException as error:
        sys.settrace(None)
        if isinstance(error, MemoryError):
            guard.exceeded = True
        return {
            "name": test["name"],
            "passed": False,
            "message": failure_message(error),
        }
    finally:
        sys.settrace(None)
        tracemalloc.stop()


def run(message_json, report):
    message = json.loads(message_json)
    limits = message["limits"]
    stdout = CappedText(limits["output_kb"] * BYTES_PER_KB)
    stderr = CappedText(limits["output_kb"] * BYTES_PER_KB)
    guard = MemoryGuard(limits["memory_mb"] * BYTES_PER_MB)
    prepare_work(message["files"])
    entry = message["entry"]
    entry_source = message["files"].get(entry, "")
    entry_path = os.path.join(WORK, entry)
    saved = (sys.stdout, sys.stderr)
    sys.stdout, sys.stderr = stdout, stderr
    try:
        for test in message["tests"]:
            report(json.dumps(run_test(entry_path, entry_source, test, guard)))
    finally:
        sys.stdout, sys.stderr = saved
    return json.dumps({"stdout": stdout.text(), "stderr": stderr.text(), "memory_exceeded": guard.exceeded})
`;

const NO_IMPORT_SCRIPTS = "importScripts is not available in the runner";

let runDriver = null;

self.importScripts = () => {
  throw new Error(NO_IMPORT_SCRIPTS);
};

async function load(indexURL) {
  const { loadPyodide } = await import(`${indexURL}pyodide.mjs`);
  const pyodide = await loadPyodide({ indexURL, stdout: () => {}, stderr: () => {} });
  pyodide.runPython(PYTHON_DRIVER);
  runDriver = pyodide.globals.get("run");
  postMessage({ kind: "loaded" });
}

function run(message) {
  const report = (testJson) => postMessage({ kind: "test", test: JSON.parse(testJson) });
  const summary = JSON.parse(runDriver(JSON.stringify(message), report));
  postMessage({ kind: "done", ...summary });
}

const HANDLERS = {
  load: (data) => load(data.indexURL),
  run: async (data) => run(data.run),
};

self.onmessage = async (event) => {
  const handler = HANDLERS[event.data?.kind];
  if (!handler) {
    return;
  }
  try {
    await handler(event.data);
  } catch (error) {
    postMessage({ kind: event.data.kind === "load" ? "failed" : "crashed", message: String(error?.message ?? error) });
  }
};
