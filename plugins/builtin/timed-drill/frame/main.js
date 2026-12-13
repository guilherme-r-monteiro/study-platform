import { activity, onGetState, onInit, onShowFeedback, ready, resize, submit } from "./frame-client.js";

const CONTRACT = "item-type@1";
const stimulusElement = document.getElementById("stimulus");
const barElement = document.getElementById("time-bar");
const categoriesElement = document.getElementById("categories");
let body = null;
let responses = [];
let shownAt = 0;
let timer = 0;
let frameRequest = 0;
let started = false;

function currentStimulus() {
  return body.stimuli[responses.length];
}

function animateBar() {
  const used = Math.min(1, (performance.now() - shownAt) / body.time_limit_ms);
  barElement.style.width = `${(1 - used) * 100}%`;
  frameRequest = used < 1 ? requestAnimationFrame(animateBar) : 0;
}

function stopTimers() {
  clearTimeout(timer);
  cancelAnimationFrame(frameRequest);
}

function finish() {
  stopTimers();
  categoriesElement.querySelectorAll("button").forEach((button) => {
    button.disabled = true;
  });
  submit({ responses });
}

function answer(category) {
  const stimulus = currentStimulus();
  if (!stimulus) {
    return;
  }
  stopTimers();
  const elapsed = Math.round(performance.now() - shownAt);
  responses = [...responses, { stimulus_id: stimulus.stimulus_id, category, response_ms: category === null ? body.time_limit_ms : elapsed }];
  activity("answer");
  showNext();
}

function showNext() {
  if (!currentStimulus()) {
    finish();
    return;
  }
  stimulusElement.textContent = currentStimulus().text;
  shownAt = performance.now();
  timer = setTimeout(() => answer(null), body.time_limit_ms);
  animateBar();
  resize();
}

function start() {
  if (started || !body) {
    return;
  }
  started = true;
  showNext();
}

function categoryButton(label, index) {
  const button = document.createElement("button");
  button.type = "button";
  button.textContent = label;
  button.dataset.testid = `drill-cat-${index}`;
  button.addEventListener("click", () => answer(label));
  return button;
}

function startWhenVisible() {
  const observer = new IntersectionObserver((entries) => {
    if (entries.some((entry) => entry.isIntersecting)) {
      observer.disconnect();
      start();
    }
  });
  observer.observe(document.querySelector("main"));
}

onInit((message) => {
  body = message.body;
  document.getElementById("prompt").textContent = body?.prompt ?? "";
  categoriesElement.replaceChildren(...(body?.categories ?? []).map(categoryButton));
  stimulusElement.textContent = "";
  resize();
  startWhenVisible();
});
onGetState(() => ({ responses }));
onShowFeedback((message) => {
  stimulusElement.textContent = "";
  barElement.style.width = "0";
  document.getElementById("feedback").textContent = message.feedback ?? "";
  const link = document.getElementById("source-link");
  link.hidden = !message.source_link?.url;
  if (message.source_link?.url) {
    link.setAttribute("href", message.source_link.url);
  }
  document.getElementById("result").hidden = false;
  resize();
});

document.getElementById("source-link").addEventListener("click", (event) => event.preventDefault());

ready(CONTRACT);
