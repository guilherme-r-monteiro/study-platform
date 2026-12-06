const CONTRACT = "tool@1";
const host = window.parent;
const countElement = document.getElementById("count");
let messageCount = 0;
let state = { count: 0 };

function send(type, fields = {}) {
  messageCount += 1;
  host.postMessage({ type, contract: CONTRACT, id: `tool-${messageCount}`, ...fields }, "*");
}

function show(nextState) {
  state = { ...nextState };
  countElement.textContent = String(state.count);
}

function change(step) {
  show({ ...state, count: state.count + step });
  send("activity", { action: step > 0 ? "plus" : "minus" });
}

const handlers = {
  init(message) {
    show(message.state ?? { count: 0 });
    send("resize", { height: document.documentElement.scrollHeight, width: document.documentElement.scrollWidth });
  },
  get_state() {
    send("state", { value: { ...state } });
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

document.getElementById("plus").addEventListener("click", () => change(1));
document.getElementById("minus").addEventListener("click", () => change(-1));

send("ready");
