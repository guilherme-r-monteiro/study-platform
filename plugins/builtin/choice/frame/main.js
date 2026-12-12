import { activity, onGetState, onInit, onShowFeedback, ready, resize, submit } from "./frame-client.js";

const CONTRACT = "item-type@1";
const promptElement = document.getElementById("prompt");
const optionsElement = document.getElementById("options");
const submitButton = document.getElementById("submit");
let options = [];
let multiple = false;
let selected = [];

function mark() {
  [...optionsElement.children].forEach((button, index) => button.setAttribute("aria-checked", String(selected.includes(index))));
}

function toggled(index) {
  if (!multiple) {
    return [index];
  }
  return selected.includes(index) ? selected.filter((other) => other !== index) : [...selected, index].sort((a, b) => a - b);
}

function optionButton(label, index) {
  const button = document.createElement("button");
  button.type = "button";
  button.setAttribute("role", multiple ? "checkbox" : "radio");
  button.textContent = label;
  button.dataset.testid = `option-${index}`;
  button.addEventListener("click", () => {
    selected = toggled(index);
    mark();
    resize();
    activity("select");
  });
  return button;
}

function markWrong(correct) {
  selected
    .filter((index) => !correct.includes(index))
    .forEach((index) => optionsElement.children[index]?.setAttribute("aria-invalid", "true"));
}

function correctText(answer) {
  if (typeof answer === "string") {
    return answer;
  }
  return (answer?.correct ?? []).map((index) => options[index]).join("\n");
}

function showResult(message, correctText) {
  document.getElementById("feedback").textContent = message.feedback ?? "";
  document.getElementById("correct-answer").textContent = correctText;
  const link = document.getElementById("source-link");
  const url = message.source_link?.url;
  link.hidden = !url;
  if (url) {
    link.setAttribute("href", url);
  }
  document.getElementById("result").hidden = false;
}

document.getElementById("source-link").addEventListener("click", (event) => event.preventDefault());

onInit((message) => {
  promptElement.textContent = message.body?.prompt ?? "";
  options = message.body?.options ?? [];
  multiple = message.body?.multiple === true;
  selected = message.state?.selected ?? [];
  optionsElement.setAttribute("role", multiple ? "group" : "radiogroup");
  optionsElement.replaceChildren(...options.map(optionButton));
  mark();
  resize();
});
onGetState(() => ({ selected }));
onShowFeedback((message) => {
  [...optionsElement.children, submitButton].forEach((button) => {
    button.disabled = true;
  });
  const correct = message.correct_answer?.correct;
  if (correct) {
    markWrong(correct);
  }
  showResult(message, correctText(message.correct_answer));
  resize();
});

submitButton.addEventListener("click", () => submit({ selected }));

ready(CONTRACT);
