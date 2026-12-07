import { mountFrame } from "/js/frame-host.js";

const FEEDBACK = { score: 1, feedback: "Correct. This feedback comes from the harness." };
const SUBMIT_FEEDBACK = {
  score: 0,
  rating: 1,
  feedback: "Fixture feedback",
  correct_answer: "fixture answer",
  source_link: { unit_id: "u-fixture", url: "#/source/fixture" },
};
const config = document.body.dataset;
const answer = new URLSearchParams(window.location.search).get("answer");
const statusElement = document.querySelector("[data-testid=harness-status]");
const outputElement = document.querySelector("[data-testid=harness-output]");
const frameBox = document.querySelector("[data-testid=frame-box]");
const getStateButton = document.querySelector("[data-testid=get-state]");
const feedbackButton = document.querySelector("[data-testid=send-feedback]");
const INIT_FIELDS = {
  "item-type": (fixture) => ({ body: fixture, ...(answer && { answer: JSON.parse(answer) }) }),
  tool: (fixture) => ({ state: fixture }),
  renderer: (fixture) => ({ block: fixture }),
  "code-runner": (fixture) => ({ limits: fixture.run?.limits ?? {} }),
};
let messages = [];
let outputHeld = false;

class HarnessError extends Error {
  constructor(code, message) {
    super(message);
    this.code = code;
  }
}

function show(status) {
  statusElement.textContent = status;
}

function record(type, value) {
  messages = [...messages, { type, value }];
  if (!outputHeld) {
    outputElement.textContent = JSON.stringify(value, null, 2);
  }
}

function showError(error) {
  const code = error?.code ?? "harness_error";
  record("error", { code, message: String(error?.message ?? error) });
  show(`error: ${code}`);
}

async function loadFixture(address = config.fixture) {
  if (!address) {
    return {};
  }
  const response = await fetch(address);
  if (!response.ok) {
    throw new HarnessError("fixture_unreadable", `${address} gave status ${response.status}`);
  }
  return response.json();
}

function pluginBase() {
  const relative = new URLSearchParams(window.location.search).get("fixture") ?? "";
  return config.fixture.endsWith(relative) ? config.fixture.slice(0, config.fixture.length - relative.length) : "";
}

async function runFixture(handle, relative) {
  const fixture = await loadFixture(pluginBase() + relative);
  return runProgram(handle, fixture.run);
}

async function getState(handle) {
  const value = await handle.getState();
  record("state", value);
  show("state-ok");
  return value;
}

async function runProgram(handle, message) {
  const result = await handle.run(message);
  record("result", result);
  show("run-ok");
  return result;
}

function sendFeedback(handle) {
  handle.showFeedback(FEEDBACK);
  record("show_feedback", FEEDBACK);
  show("feedback-shown");
}

function answerSubmit(handle) {
  let awaitingResize = false;
  handle.onSubmit(() => {
    outputHeld = true;
    awaitingResize = true;
    handle.showFeedback(SUBMIT_FEEDBACK);
  });
  handle.onResize(() => {
    if (awaitingResize) {
      awaitingResize = false;
      show("feedback-shown");
    }
  });
}

const MODE_ACTIONS = {
  frame: async () => {},
  run: (handle, fixture) => runProgram(handle, fixture.run),
  feedback: async (handle) => answerSubmit(handle),
};

function watch(handle) {
  handle.onResize((size) => record("resize", size));
  handle.onSubmit((value) => record("submit", value));
  handle.onActivity((value) => record("activity", value));
  handle.onError((value) => {
    record("error", value);
    show(`error: ${value.code}`);
  });
}

function wireButtons(handle) {
  getStateButton.addEventListener("click", () => getState(handle).catch(showError));
  feedbackButton.addEventListener("click", () => sendFeedback(handle));
}

async function start() {
  const fixture = await loadFixture();
  const init = INIT_FIELDS[config.kind]?.(fixture) ?? {};
  const handle = await mountFrame(frameBox, { src: config.src, contract: config.contract, title: config.title, init });
  watch(handle);
  wireButtons(handle);
  window.harness = {
    get messages() {
      return messages;
    },
    getState: () => getState(handle),
    run: (message) => runProgram(handle, message),
    showFeedback: () => sendFeedback(handle),
  };
  if (config.mode === "run") {
    window.harnessRun = (relative) => runFixture(handle, relative);
  }
  show("ready");
  await (MODE_ACTIONS[config.mode] ?? MODE_ACTIONS.frame)(handle, fixture);
}

start().catch(showError);
