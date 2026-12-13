import { onGetState, onInit, onShowFeedback, ready, resize } from "./frame-client.js";

const CONTRACT = "item-type@1";
const promptElement = document.getElementById("prompt");
const textElement = document.getElementById("text");
const feedbackElement = document.getElementById("feedback");

onInit((message) => {
  promptElement.textContent = message.body?.prompt ?? "";
  textElement.textContent = message.body?.text ?? "";
  resize();
});
onGetState(() => ({ files: [] }));
onShowFeedback((message) => {
  feedbackElement.textContent = message.feedback ?? "";
  resize();
});

ready(CONTRACT);
