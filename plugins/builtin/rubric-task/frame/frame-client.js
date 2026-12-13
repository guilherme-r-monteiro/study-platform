const host = window.parent;
let contract = "";
let counter = 0;
let handlers = { init: [], get_state: [], show_feedback: [], files_ready: [] };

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

export function onFilesReady(fn) {
  on("files_ready", fn);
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

export function error(code, message) {
  send("error", { code, message });
}

window.addEventListener("message", (event) => {
  const message = event.data;
  if (event.source !== host || message === null || typeof message !== "object" || !Object.hasOwn(handlers, message.type)) {
    return;
  }
  handlers[message.type].forEach((fn) => fn(message));
});
