const CONTRACT = "code-runner@1";
const host = window.parent;
const statusElement = document.getElementById("status");
const BYTES_PER_MB = 1024 * 1024;
const BYTES_PER_KB = 1024;
const DEFAULT_LIMITS = { time_ms: 3000, memory_mb: 128, output_kb: 16 };
const MEMORY_ERROR_PATTERN = /memory|allocation/i;
let messageCount = 0;

function send(type, fields = {}) {
  messageCount += 1;
  host.postMessage({ type, contract: CONTRACT, id: `runner-${messageCount}`, ...fields }, "*");
}

function prelude(files, limits) {
  return `
const __files = ${JSON.stringify(files)};
const __memoryLimit = ${limits.memory_mb * BYTES_PER_MB};
const __outputLimit = ${limits.output_kb * BYTES_PER_KB};
const __stdout = [];
const __stderr = [];
const __memory = { allocated: 0, exceeded: false };
const __NativeArrayBuffer = ArrayBuffer;
self.ArrayBuffer = new Proxy(__NativeArrayBuffer, {
  construct(target, args) {
    __memory.allocated += Number(args[0]) || 0;
    if (__memory.allocated > __memoryLimit) {
      __memory.exceeded = true;
      throw new RangeError("memory limit exceeded");
    }
    return Reflect.construct(target, args);
  },
});
const __blocked = (name) => function () {
  throw new Error(name + " is blocked: the runner has no network");
};
self.fetch = __blocked("fetch");
self.XMLHttpRequest = __blocked("XMLHttpRequest");
self.WebSocket = __blocked("WebSocket");
self.EventSource = __blocked("EventSource");
self.importScripts = __blocked("importScripts");
self.console = {
  log: (...parts) => __stdout.push(parts.join(" ")),
  error: (...parts) => __stderr.push(parts.join(" ")),
};
function readFile(name) {
  if (!Object.prototype.hasOwnProperty.call(__files, name)) {
    throw new Error("file not found: " + name);
  }
  return __files[name];
}
const __tests = [];
`;
}

function testSource(test) {
  return `__tests.push({ name: ${JSON.stringify(test.name)}, run: () => {\n${test.code}\n} });\n`;
}

const EPILOGUE = `
const __capped = (lines) => lines.join("\\n").slice(0, __outputLimit);
const __results = __tests.map((test) => {
  try {
    test.run();
    return { name: test.name, passed: true, message: "" };
  } catch (error) {
    return { name: test.name, passed: false, message: String((error && error.message) || error) };
  }
});
postMessage({ tests: __results, stdout: __capped(__stdout), stderr: __capped(__stderr), memory_exceeded: __memory.exceeded });
`;

function workerSource(message, limits) {
  const entrySource = message.files[message.entry] ?? "";
  return [prelude(message.files, limits), entrySource, "\n", ...message.tests.map(testSource), EPILOGUE].join("");
}

function failAll(tests, text) {
  return tests.map((test) => ({ name: test.name, passed: false, message: text }));
}

function run(message) {
  const limits = { ...DEFAULT_LIMITS, ...message.limits };
  const url = URL.createObjectURL(new Blob([workerSource(message, limits)], { type: "text/javascript" }));
  const worker = new Worker(url);
  let finished = false;
  statusElement.textContent = "Running";
  const finish = (fields) => {
    if (finished) {
      return;
    }
    finished = true;
    clearTimeout(timer);
    worker.terminate();
    URL.revokeObjectURL(url);
    statusElement.textContent = fields.timed_out ? "Stopped at the time limit" : "Done";
    host.postMessage({ type: "result", contract: CONTRACT, id: message.id, ...fields }, "*");
  };
  const timer = setTimeout(() => {
    finish({ tests: failAll(message.tests, "time limit reached"), stdout: "", stderr: "", timed_out: true, memory_exceeded: false });
  }, limits.time_ms);
  worker.onmessage = (event) => finish({ ...event.data, timed_out: false });
  worker.onerror = (event) => {
    event.preventDefault();
    const text = event.message || "the program stopped";
    finish({ tests: failAll(message.tests, text), stdout: "", stderr: text, timed_out: false, memory_exceeded: MEMORY_ERROR_PATTERN.test(text) });
  };
}

const handlers = {
  init() {
    statusElement.textContent = "Ready";
    send("resize", { height: document.documentElement.scrollHeight, width: document.documentElement.scrollWidth });
  },
  run,
  get_state() {
    send("state", { value: {} });
  },
};

window.addEventListener("message", (event) => {
  if (event.source !== host) {
    return;
  }
  const handler = handlers[event.data?.type];
  if (handler) {
    handler(event.data);
  }
});

send("ready");
