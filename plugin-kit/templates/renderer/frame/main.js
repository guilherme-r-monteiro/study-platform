const CONTRACT = "renderer@1";
const LANGUAGE = "upper";
const host = window.parent;
const blockElement = document.getElementById("block");
let messageCount = 0;

function send(type, fields = {}) {
  messageCount += 1;
  host.postMessage({ type, contract: CONTRACT, id: `renderer-${messageCount}`, ...fields }, "*");
}

function render(block) {
  if (block?.language !== LANGUAGE) {
    send("error", { code: "unsupported_language", message: `This renderer takes only the language ${LANGUAGE}.` });
    return;
  }
  blockElement.textContent = block.source.toUpperCase();
  send("resize", { height: document.documentElement.scrollHeight, width: document.documentElement.scrollWidth });
}

const handlers = {
  init(message) {
    render(message.block);
  },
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
