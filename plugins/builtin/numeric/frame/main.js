import { activity, onGetState, onInit, onShowFeedback, ready, resize, submit } from "./frame-client.js";

const CONTRACT = "item-type@1";
const ENTER_KEY = "Enter";
const promptElement = document.getElementById("prompt");
const answerElement = document.getElementById("answer");
const submitButton = document.getElementById("submit");

function currentInput() {
  return { value: answerElement.value };
}

function correctText(answer) {
  return typeof answer === "string" ? answer : [answer?.value, answer?.unit].join(" ").trim();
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
  answerElement.value = message.state?.value ?? "";
  document.getElementById("unit").textContent = message.body?.unit ?? "";
  resize();
});
onGetState(() => currentInput());
onShowFeedback((message) => {
  answerElement.disabled = true;
  submitButton.disabled = true;
  showResult(message, correctText(message.correct_answer));
  resize();
});

answerElement.addEventListener("input", () => activity("input"));
answerElement.addEventListener("keydown", (event) => {
  if (event.key === ENTER_KEY && !event.isComposing) {
    event.preventDefault();
    submit(currentInput());
  }
});
submitButton.addEventListener("click", () => submit(currentInput()));

ready(CONTRACT);
