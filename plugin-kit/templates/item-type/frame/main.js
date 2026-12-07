import { activity, onGetState, onInit, onShowFeedback, ready, resize, submit } from "./frame-client.js";

const CONTRACT = "item-type@1";
const ENTER_KEY = "Enter";
const promptElement = document.getElementById("prompt");
const answerElement = document.getElementById("answer");
const feedbackElement = document.getElementById("feedback");

function currentInput() {
  return { value: answerElement.value };
}

onInit((message) => {
  promptElement.textContent = message.body?.prompt ?? "";
  answerElement.value = message.state?.value ?? "";
  resize();
});
onGetState(() => currentInput());
onShowFeedback((message) => {
  feedbackElement.textContent = message.feedback ?? "";
  answerElement.disabled = true;
  resize();
});

answerElement.addEventListener("input", () => activity("input"));
answerElement.addEventListener("keydown", (event) => {
  if (event.key === ENTER_KEY) {
    event.preventDefault();
    submit(currentInput());
  }
});
document.getElementById("submit").addEventListener("click", () => submit(currentInput()));

ready(CONTRACT);
