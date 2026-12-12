const host = window.parent;
let contract = "";
let counter = 0;
let runId = "";
let handlers = { init: [], get_state: [], show_feedback: [], run: [], run_result: [] };

function send(type, fields = {}) {
  counter += 1;
  host.postMessage({ id: `frame-${counter}`, ...fields, type, contract }, "*");
}

function on(type, fn) {
  handlers = { ...handlers, [type]: [...handlers[type], fn] };
}

export function ready(contractName) {
  contract = contractName;
  send("ready");
}

export function onInit(fn) {
  on("init", fn);
}

export function onGetState(fn) {
  on("get_state", (message) => state(fn(message)));
}

export function onShowFeedback(fn) {
  on("show_feedback", fn);
}

export function onRun(fn) {
  on("run", fn);
}

export function onRunResult(fn) {
  on("run_result", fn);
}

export function requestRun(files, entry) {
  send("run_request", { files, entry, scope: "visible" });
}

export function submit(input) {
  send("submit", { value: input });
}

export function state(value) {
  send("state", { value });
}

export function resize() {
  send("resize", { height: document.documentElement.scrollHeight, width: document.documentElement.scrollWidth });
}

export function activity(action) {
  send("activity", action ? { action } : {});
}

export function result(value) {
  send("result", { id: runId || `frame-result-${counter}`, ...value });
}

export function error(code, message) {
  send("error", { code, message });
}

window.addEventListener("message", (event) => {
  const message = event.data;
  if (event.source !== host || message === null || typeof message !== "object" || !Object.hasOwn(handlers, message.type)) {
    return;
  }
  if (message.type === "run") {
    runId = message.id;
  }
  handlers[message.type].forEach((fn) => fn(message));
});
