import { activity, onGetState, onInit, onShowFeedback, ready, resize, submit } from "./frame-client.js";

const CONTRACT = "item-type@1";
const RESULT_LINE = /^(.+?): (\d+)%\. ?(.*)$/;
const PASS_PERCENT = 100;
const promptElement = document.getElementById("prompt");
const stepsElement = document.getElementById("steps");
const submitButton = document.getElementById("submit");
let steps = [];
let hidden = [];
let given = {};

function givenOf(step, value) {
  if (step.input_kind === "choice") {
    return { selected: value === undefined ? [] : [value] };
  }
  return { text: value ?? "", value: value ?? "" };
}

function stepInputs() {
  return steps.map((step) => ({ step_id: step.step_id, given: givenOf(step, given[step.step_id]) }));
}

function choiceControl(step) {
  const group = document.createElement("div");
  group.setAttribute("role", "radiogroup");
  group.setAttribute("aria-label", step.prompt);
  group.dataset.testid = `step-${step.step_id}-input`;
  step.options.forEach((label, index) => {
    const button = document.createElement("button");
    button.type = "button";
    button.setAttribute("role", "radio");
    button.setAttribute("aria-checked", String(given[step.step_id] === index));
    button.textContent = label;
    button.addEventListener("click", () => {
      given = { ...given, [step.step_id]: index };
      [...group.children].forEach((other, position) => other.setAttribute("aria-checked", String(position === index)));
      activity("select");
    });
    group.append(button);
  });
  return group;
}

function textControl(step) {
  const input = document.createElement("input");
  input.type = "text";
  input.autocomplete = "off";
  input.setAttribute("aria-label", step.prompt);
  input.dataset.testid = `step-${step.step_id}-input`;
  if (step.input_kind === "number") {
    input.inputMode = "decimal";
  }
  input.value = given[step.step_id] ?? "";
  input.addEventListener("input", () => {
    given = { ...given, [step.step_id]: input.value };
    activity("type");
  });
  return input;
}

function solutionElement(step) {
  const solution = document.createElement("p");
  solution.className = "solution";
  solution.dataset.testid = `step-${step.step_id}-solution`;
  solution.textContent = step.solution;
  return solution;
}

function stepBlock(step) {
  const block = document.createElement("section");
  block.className = "step";
  block.dataset.stepId = step.step_id;
  const label = document.createElement("p");
  label.textContent = step.prompt;
  const parts = [label, step.input_kind === "choice" ? choiceControl(step) : textControl(step)];
  if (step.solution && !hidden.includes(step.step_id)) {
    parts.push(solutionElement(step));
  }
  block.append(...parts);
  return block;
}

function stepResult(line) {
  const match = RESULT_LINE.exec(line);
  return match ? { stepId: match[1], percent: Number(match[2]), text: match[3] } : null;
}

function showStepResults(feedback) {
  feedback
    .split("\n")
    .map(stepResult)
    .filter(Boolean)
    .forEach(({ stepId, percent, text }) => {
      const block = stepsElement.querySelector(`[data-step-id="${CSS.escape(stepId)}"]`);
      const note = document.createElement("p");
      note.className = "step-result";
      note.dataset.testid = `step-${stepId}-score`;
      note.textContent = `${percent === PASS_PERCENT ? "✓" : "✗"} ${percent}% ${text}`;
      block?.append(note);
    });
}

onInit((message) => {
  promptElement.textContent = message.body?.prompt ?? "";
  steps = message.body?.steps ?? [];
  hidden = message.body?.hidden_solutions ?? [];
  given = Object.fromEntries((message.state?.steps ?? []).map((entry) => [entry.step_id, entry.given?.selected?.[0] ?? entry.given?.text]));
  stepsElement.replaceChildren(...steps.map(stepBlock));
  resize();
});
onGetState(() => ({ steps: stepInputs() }));
onShowFeedback((message) => {
  stepsElement.querySelectorAll("input, button").forEach((control) => {
    control.disabled = true;
  });
  submitButton.disabled = true;
  showStepResults(message.feedback ?? "");
  const link = document.getElementById("source-link");
  link.hidden = !message.source_link?.url;
  if (message.source_link?.url) {
    link.setAttribute("href", message.source_link.url);
  }
  document.getElementById("result").hidden = false;
  resize();
});

document.getElementById("source-link").addEventListener("click", (event) => event.preventDefault());
submitButton.addEventListener("click", () => submit({ steps: stepInputs() }));

ready(CONTRACT);
