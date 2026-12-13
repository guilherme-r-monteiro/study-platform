import { activity, onGetState, onInit, onShowFeedback, ready, resize, submit } from "./frame-client.js";

const CONTRACT = "item-type@1";
const TICK_MS = 1000;
const SECONDS_PER_MINUTE = 60;
const CLOCK_DIGITS = 2;
const DECIMAL_COMMA = /,/g;
const BLANK = "";
const MISSING = "Enter a number for: ";
const instructionsElement = document.getElementById("instructions");
const timerElement = document.getElementById("timer");
const metricsElement = document.getElementById("metrics");
const notesElement = document.getElementById("notes");
const problemElement = document.getElementById("problem");
const submitButton = document.getElementById("submit");

let metrics = [];
let startedAt = Date.now();

function pad(value) {
  return String(value).padStart(CLOCK_DIGITS, "0");
}

function tick() {
  const seconds = Math.floor((Date.now() - startedAt) / TICK_MS);
  timerElement.textContent = `${pad(Math.floor(seconds / SECONDS_PER_MINUTE))}:${pad(seconds % SECONDS_PER_MINUTE)}`;
}

function metricField(metric, saved) {
  const row = document.createElement("div");
  row.className = "metric";
  const label = document.createElement("label");
  label.htmlFor = `metric-${metric.name}`;
  label.textContent = metric.unit ? `${metric.label} (${metric.unit})` : metric.label;
  const input = document.createElement("input");
  input.id = `metric-${metric.name}`;
  input.name = metric.name;
  input.type = "text";
  input.inputMode = "decimal";
  input.autocomplete = "off";
  input.dataset.testid = `metric-${metric.name}`;
  input.value = saved?.[metric.name] === undefined ? BLANK : String(saved[metric.name]);
  input.addEventListener("input", () => activity("input"));
  row.append(label, input);
  return row;
}

function fieldOf(metric) {
  return document.getElementById(`metric-${metric.name}`);
}

function numberOf(metric) {
  const text = fieldOf(metric).value.replace(DECIMAL_COMMA, ".").trim();
  return text === BLANK ? Number.NaN : Number(text);
}

function currentValues() {
  const entered = metrics.map((metric) => [metric.name, numberOf(metric)]);
  return Object.fromEntries(entered.filter(([, value]) => Number.isFinite(value)));
}

function currentInput() {
  const values = currentValues();
  const notes = notesElement.value;
  return notes === BLANK ? { values } : { values, notes };
}

function invalidMetrics() {
  return metrics.filter((metric) => !Number.isFinite(numberOf(metric)));
}

function trySubmit() {
  const invalid = invalidMetrics();
  problemElement.hidden = invalid.length === 0;
  problemElement.textContent = invalid.length === 0 ? BLANK : MISSING + invalid.map((metric) => metric.label).join(", ");
  if (invalid.length === 0) {
    submit(currentInput());
  }
  resize();
}

onInit((message) => {
  const body = message.body ?? {};
  metrics = body.metrics ?? [];
  instructionsElement.textContent = body.instructions ?? BLANK;
  metricsElement.replaceChildren(...metrics.map((metric) => metricField(metric, message.state?.values)));
  notesElement.value = message.state?.notes ?? BLANK;
  startedAt = Date.now();
  tick();
  resize();
});
onGetState(() => ({ values: currentValues(), notes: notesElement.value }));
onShowFeedback((message) => {
  metrics.forEach((metric) => {
    fieldOf(metric).disabled = true;
  });
  notesElement.disabled = true;
  submitButton.disabled = true;
  document.getElementById("feedback").textContent = message.feedback ?? BLANK;
  document.getElementById("result").hidden = false;
  clearInterval(timerHandle);
  resize();
});

notesElement.addEventListener("input", () => activity("input"));
submitButton.addEventListener("click", trySubmit);
metricsElement.addEventListener("submit", (event) => event.preventDefault());

const timerHandle = setInterval(tick, TICK_MS);
ready(CONTRACT);
