import { loading, onGetState, onInit, onRun, ready, resize, result } from "./frame-client.js";

const CONTRACT = "code-runner@1";
const INDEX_URL = new URL("pyodide/", import.meta.url).href;
const WORKER_SOURCE_URL = new URL("runner-worker.js", import.meta.url).href;
const LIMITS_MAX = { time_ms: 10000, memory_mb: 256, output_kb: 64 };
const DEFAULT_LIMITS = { time_ms: 3000, memory_mb: 128, output_kb: 16 };
const TIME_LIMIT_MESSAGE = "time limit";
const SPARE_WORKERS = 3;
const START_FAILED_MESSAGE = "the Python runner did not start";
const MEMORY_ERROR_PATTERN = /memory|out of bounds|allocation|OOM/i;
const STATUS_TEXT = { ready: "Ready", loading: "Loading Python", running: "Running", done: "Done", stopped: "Stopped at the time limit" };
const statusElement = document.getElementById("status");

let workerSource = null;
let spares = [];
let queue = Promise.resolve();

function showStatus(key) {
  statusElement.textContent = STATUS_TEXT[key];
}

function loadWorkerSource() {
  workerSource = workerSource ?? fetch(WORKER_SOURCE_URL).then((response) => response.text());
  return workerSource;
}

function waitForLoad(worker) {
  return new Promise((resolve, reject) => {
    worker.onmessage = (event) => (event.data.kind === "loaded" ? resolve() : reject(new Error(event.data.message)));
    worker.onerror = (event) => {
      event.preventDefault();
      reject(new Error(event.message || START_FAILED_MESSAGE));
    };
  });
}

async function startWorker() {
  const source = await loadWorkerSource();
  const url = URL.createObjectURL(new Blob([source], { type: "text/javascript" }));
  const worker = new Worker(url);
  const loaded = waitForLoad(worker);
  worker.postMessage({ kind: "load", indexURL: INDEX_URL });
  await loaded.finally(() => URL.revokeObjectURL(url));
  return worker;
}

function startSpare() {
  const entry = { loaded: false, promise: null };
  entry.promise = startWorker().then((worker) => {
    entry.loaded = true;
    return worker;
  });
  entry.promise.catch(() => {});
  return entry;
}

function fillSpares() {
  spares = [...spares, ...Array.from({ length: SPARE_WORKERS - spares.length }, startSpare)];
}

function takeSpare() {
  const index = Math.max(0, spares.findIndex((entry) => entry.loaded));
  const taken = spares[index] ?? startSpare();
  spares = spares.filter((entry) => entry !== taken);
  fillSpares();
  return taken;
}

function clampedLimits(limits) {
  const merged = { ...DEFAULT_LIMITS, ...limits };
  return Object.fromEntries(Object.entries(LIMITS_MAX).map(([key, max]) => [key, Math.max(1, Math.min(Number(merged[key]) || DEFAULT_LIMITS[key], max))]));
}

function testResults(tests, reported, fallbackMessage) {
  return tests.map((test, index) => reported[index] ?? { name: test.name, passed: false, message: fallbackMessage });
}

function finish(message, fields) {
  showStatus(fields.timed_out ? "stopped" : "done");
  resize();
  return { id: message.id, stdout: "", stderr: "", timed_out: false, memory_exceeded: false, ...fields };
}

function startFailure(message, error) {
  const text = String(error?.message ?? error) || START_FAILED_MESSAGE;
  return finish(message, { tests: testResults(message.tests, [], text), stderr: text });
}

function crashFields(tests, reported, text) {
  return { tests: testResults(tests, reported, text), stderr: text, memory_exceeded: MEMORY_ERROR_PATTERN.test(text) };
}

function runInWorker(worker, message, limits) {
  return new Promise((resolve) => {
    let reported = [];
    const settle = (fields) => {
      clearTimeout(timer);
      worker.terminate();
      resolve(finish(message, fields));
    };
    const timer = setTimeout(() => {
      settle({ tests: testResults(message.tests, reported, TIME_LIMIT_MESSAGE), timed_out: true });
    }, limits.time_ms);
    worker.onmessage = (event) => {
      const data = event.data;
      if (data.kind === "test") {
        reported = [...reported, data.test];
      } else if (data.kind === "done") {
        settle({ tests: testResults(message.tests, reported, ""), stdout: data.stdout, stderr: data.stderr, memory_exceeded: data.memory_exceeded });
      } else if (data.kind === "crashed") {
        settle(crashFields(message.tests, reported, data.message));
      }
    };
    worker.onerror = (event) => {
      event.preventDefault();
      settle(crashFields(message.tests, reported, event.message || START_FAILED_MESSAGE));
    };
    worker.postMessage({ kind: "run", run: { files: message.files, entry: message.entry, tests: message.tests, limits } });
  });
}

async function execute(message) {
  const limits = clampedLimits(message.limits);
  showStatus("loading");
  const taken = takeSpare();
  if (!taken.loaded) {
    loading();
  }
  try {
    const worker = await taken.promise;
    showStatus("running");
    return await runInWorker(worker, message, limits);
  } catch (error) {
    return startFailure(message, error);
  }
}

onInit(() => {
  showStatus("ready");
  resize();
});
onGetState(() => ({}));
onRun((message) => {
  queue = queue.then(() => execute(message)).then(result);
});

fillSpares();
ready(CONTRACT);
