const CONTRACT = "item-type@1";
const host = window.parent;
const promptElement = document.getElementById("prompt");
const answerElement = document.getElementById("answer");
const feedbackElement = document.getElementById("feedback");
let messageCount = 0;

function send(type, fields = {}) {
  messageCount += 1;
  host.postMessage({ type, contract: CONTRACT, id: `item-${messageCount}`, ...fields }, "*");
}

function currentInput() {
  return { value: answerElement.value };
}

function reportSize() {
  send("resize", { height: document.documentElement.scrollHeight, width: document.documentElement.scrollWidth });
}

const handlers = {
  init(message) {
    promptElement.textContent = message.body?.prompt ?? "";
    answerElement.value = message.state?.value ?? "";
    reportSize();
  },
  get_state() {
    send("state", { value: currentInput() });
  },
  show_feedback(message) {
    feedbackElement.textContent = message.feedback ?? "";
    answerElement.disabled = true;
    reportSize();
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

answerElement.addEventListener("input", () => send("activity", { action: "input" }));

document.getElementById("item-form").addEventListener("submit", (event) => {
  event.preventDefault();
  send("submit", { value: currentInput() });
});

send("ready");
