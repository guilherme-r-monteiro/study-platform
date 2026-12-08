const PYTHON_DRIVER = String.raw`
import builtins
import io
import json
import os
import shutil
import sys
import tracemalloc
import traceback
import types

WORK = "/work"
CUT_TEXT = "\n[output cut]"
BYTES_PER_MB = 1024 * 1024
BYTES_PER_KB = 1024
HOST_MODULES = ("js", "pyodide", "pyodide_js", "_pyodide", "_pyodide_core")
CURRENT = {}
EXEC = exec
COMPILE = compile
LOADS = json.loads
MAIN_MODULE = "__main__"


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


def is_host_module(name):
    return name.split(".")[0] in HOST_MODULES


class HostModuleBlocker:
    @staticmethod
    def find_spec(name, path=None, target=None):
        if is_host_module(name):
            raise ImportError(name + " is not available in the runner")
        return None


CLEAN_BUILTINS = dict(builtins.__dict__)
CLEAN_PATH = list(sys.path)
CLEAN_META_PATH = list(sys.meta_path)
HOST_MODULE_ENTRIES = {}


def enter_learner_state(module):
    builtins.__dict__.clear()
    builtins.__dict__.update(CLEAN_BUILTINS)
    HOST_MODULE_ENTRIES.update({name: module for name, module in sys.modules.items() if is_host_module(name)})
    for name in set(sys.modules) - set(CLEAN_MODULES):
        del sys.modules[name]
    sys.modules.update(CLEAN_MODULES)
    sys.modules[MAIN_MODULE] = module
    sys.path[:] = [WORK, *CLEAN_PATH]
    sys.meta_path[:] = [HostModuleBlocker, *CLEAN_META_PATH]


def leave_learner_state():
    sys.meta_path[:] = CLEAN_META_PATH
    sys.modules.update(HOST_MODULE_ENTRIES)
    sys.modules[MAIN_MODULE] = CLEAN_MODULES[MAIN_MODULE]


def failure_message(error):
    return "".join(traceback.format_exception_only(type(error), error)).strip()


def failed(name, error):
    return {"name": name, "passed": False, "message": failure_message(error)}


def learner_module(entry_path):
    module = types.ModuleType(MAIN_MODULE)
    module.__file__ = entry_path
    return module


def run_test(entry_path, entry_source, name, code, guard):
    try:
        entry_code = COMPILE(entry_source, entry_path, "exec")
        test_code = COMPILE(code, "<test " + name + ">", "exec")
    except (SyntaxError, ValueError) as error:
        return failed(name, error)
    module = learner_module(entry_path)
    enter_learner_state(module)
    tracemalloc.start()
    sys.settrace(guard.trace)
    try:
        EXEC(entry_code, module.__dict__)
        EXEC(test_code, module.__dict__)
        return {"name": name, "passed": True, "message": ""}
    except BaseException as error:
        sys.settrace(None)
        if isinstance(error, MemoryError):
            guard.exceeded = True
        return failed(name, error)
    finally:
        sys.settrace(None)
        tracemalloc.stop()
        leave_learner_state()


def start(message_json):
    message = LOADS(message_json)
    limits = message["limits"]
    entry = message["entry"]
    CURRENT.clear()
    CURRENT.update(
        entry_path=os.path.join(WORK, entry),
        entry_source=message["files"].get(entry, ""),
        stdout=CappedText(limits["output_kb"] * BYTES_PER_KB),
        stderr=CappedText(limits["output_kb"] * BYTES_PER_KB),
        guard=MemoryGuard(limits["memory_mb"] * BYTES_PER_MB),
    )
    prepare_work(message["files"])


def run_one(test_json):
    test = LOADS(test_json)
    saved = (sys.stdout, sys.stderr)
    sys.stdout, sys.stderr = CURRENT["stdout"], CURRENT["stderr"]
    try:
        result = run_test(CURRENT["entry_path"], CURRENT["entry_source"], test["name"], test["code"], CURRENT["guard"])
    finally:
        sys.stdout, sys.stderr = saved
    return (result["name"], result["passed"], result["message"])


def finish():
    return (CURRENT["stdout"].text(), CURRENT["stderr"].text(), CURRENT["guard"].exceeded)


CLEAN_MODULES = {name: module for name, module in sys.modules.items() if not is_host_module(name)}
`;

const NO_IMPORT_SCRIPTS = "importScripts is not available in the runner";

const HIDDEN_GLOBALS = ["postMessage"];
const DRIVER_FUNCTIONS = ["start", "run_one", "finish"];
const post = self.postMessage.bind(self);

let driver = null;

self.importScripts = () => {
  throw new Error(NO_IMPORT_SCRIPTS);
};

function hideGlobal(name) {
  for (let target = self; target; target = Object.getPrototypeOf(target)) {
    delete target[name];
  }
}

function takeTuple(proxy) {
  const values = proxy.toJs();
  proxy.destroy();
  return values;
}

async function load(indexURL) {
  const { loadPyodide } = await import(`${indexURL}pyodide.mjs`);
  const pyodide = await loadPyodide({ indexURL, stdout: () => {}, stderr: () => {} });
  const scope = pyodide.toPy({});
  pyodide.runPython(PYTHON_DRIVER, { globals: scope });
  driver = Object.fromEntries(DRIVER_FUNCTIONS.map((name) => [name, scope.get(name)]));
  HIDDEN_GLOBALS.forEach(hideGlobal);
  post({ kind: "loaded" });
}

function run(message) {
  driver.start(JSON.stringify({ files: message.files, entry: message.entry, limits: message.limits }));
  for (const test of message.tests) {
    const [name, passed, text] = takeTuple(driver.run_one(JSON.stringify({ name: test.name, code: test.code })));
    post({ kind: "test", test: { name, passed, message: text } });
  }
  const [stdout, stderr, memoryExceeded] = takeTuple(driver.finish());
  post({ kind: "done", stdout, stderr, memory_exceeded: memoryExceeded });
}

const HANDLERS = {
  load: (data) => load(data.indexURL),
  run: async (data) => run(data.run),
};

self.addEventListener("message", async (event) => {
  const handler = HANDLERS[event.data?.kind];
  if (!event.isTrusted || !handler) {
    return;
  }
  try {
    await handler(event.data);
  } catch (error) {
    post({ kind: event.data.kind === "load" ? "failed" : "crashed", message: String(error?.message ?? error) });
  }
});
