import { activity, error, onGetState, onInit, onShowFeedback, ready, resize, submit } from "./frame-client.js";

const CONTRACT = "item-type@1";
const TOO_LARGE = "image_too_large";
const stageElement = document.getElementById("stage");
const labelElement = document.getElementById("label");
const marksElement = document.getElementById("marks");
const submitButton = document.getElementById("submit");
let marks = [];
let locked = false;
let imageElement = null;

function clamp(value) {
  return Math.min(1, Math.max(0, value));
}

function dot(mark, index) {
  const element = document.createElement("span");
  element.className = "dot";
  element.dataset.testid = `region-dot-${index}`;
  element.style.left = `${mark.x * 100}%`;
  element.style.top = `${mark.y * 100}%`;
  return element;
}

function markRow(mark, index) {
  const row = document.createElement("li");
  row.className = "row";
  row.dataset.testid = `region-mark-${index}`;
  const text = document.createElement("span");
  text.textContent = `${mark.label} (${Math.round(mark.x * 100)}%, ${Math.round(mark.y * 100)}%)`;
  const remove = document.createElement("button");
  remove.type = "button";
  remove.textContent = "Remove";
  remove.setAttribute("aria-label", `Remove mark ${mark.label}`);
  remove.dataset.testid = `region-remove-${index}`;
  remove.disabled = locked;
  remove.addEventListener("click", () => {
    marks = marks.filter((_, position) => position !== index);
    activity("remove");
    render();
  });
  row.append(text, remove);
  return row;
}

function render() {
  stageElement.querySelectorAll(".dot").forEach((element) => element.remove());
  stageElement.append(...marks.map(dot));
  marksElement.replaceChildren(...marks.map(markRow));
  resize();
}

function place(event) {
  if (locked || !labelElement.value) {
    return;
  }
  const box = imageElement.getBoundingClientRect();
  const mark = { label: labelElement.value, x: clamp((event.clientX - box.left) / box.width), y: clamp((event.clientY - box.top) / box.height) };
  marks = [...marks, mark];
  activity("mark");
  render();
}

function showImage(image) {
  if (image?.too_large) {
    error(TOO_LARGE, "The image is larger than 4 MB.");
    return;
  }
  imageElement = document.createElement("img");
  imageElement.dataset.testid = "region-image";
  imageElement.alt = image?.alt ?? "";
  imageElement.addEventListener("load", resize);
  imageElement.addEventListener("click", place);
  if (image?.data_url) {
    imageElement.src = image.data_url;
  }
  stageElement.replaceChildren(imageElement);
}

onInit((message) => {
  document.getElementById("prompt").textContent = message.body?.prompt ?? "";
  const labels = message.body?.labels ?? [];
  labelElement.replaceChildren(...labels.map((label) => new Option(label, label)));
  marks = message.state?.marks ?? [];
  showImage(message.body?.image);
  render();
});
onGetState(() => ({ marks }));
onShowFeedback((message) => {
  locked = true;
  submitButton.disabled = true;
  labelElement.disabled = true;
  document.getElementById("feedback").textContent = message.feedback ?? "";
  const link = document.getElementById("source-link");
  link.hidden = !message.source_link?.url;
  if (message.source_link?.url) {
    link.setAttribute("href", message.source_link.url);
  }
  document.getElementById("result").hidden = false;
  render();
});

document.getElementById("source-link").addEventListener("click", (event) => event.preventDefault());
submitButton.addEventListener("click", () => submit({ marks }));

ready(CONTRACT);
