import { activity, onGetState, onInit, onShowFeedback, ready, resize, submit } from "./frame-client.js";

const CONTRACT = "item-type@1";
const RATINGS = ["Again", "Hard", "Good", "Easy"];
const frontElement = document.getElementById("front");
const backElement = document.getElementById("back");
const showButton = document.getElementById("show-answer");
const ratingsElement = document.getElementById("ratings");
let back = "";
let given = {};

function mark() {
  [...ratingsElement.children].forEach((button, index) => button.setAttribute("aria-pressed", String(given.rating === index + 1)));
}

function rate(rating) {
  given = { rating };
  mark();
  resize();
  submit(given);
}

function ratingButton(label, index) {
  const button = document.createElement("button");
  button.type = "button";
  button.textContent = label;
  button.dataset.testid = `rate-${index + 1}`;
  button.addEventListener("click", () => rate(index + 1));
  return button;
}

function reveal() {
  backElement.textContent = back;
  backElement.hidden = false;
  showButton.hidden = true;
  ratingsElement.replaceChildren(...RATINGS.map(ratingButton));
  mark();
  resize();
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
  frontElement.textContent = message.body?.front ?? "";
  back = message.answer?.back ?? "";
  given = message.state ?? {};
  if (given.rating) {
    reveal();
  }
  resize();
});
onGetState(() => given);
onShowFeedback((message) => {
  [...ratingsElement.children, showButton].forEach((button) => {
    button.disabled = true;
  });
  const answer = message.correct_answer;
  showResult(message, typeof answer === "string" ? answer : (answer?.back ?? ""));
  resize();
});

showButton.addEventListener("click", () => {
  activity("reveal");
  reveal();
});

ready(CONTRACT);
