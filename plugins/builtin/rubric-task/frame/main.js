import { activity, onFilesReady, onGetState, onInit, onShowFeedback, ready, resize, submit } from "./frame-client.js";

const CONTRACT = "item-type@1";
const criteriaForm = document.getElementById("criteria");
const waitingNote = document.getElementById("waiting");
const submitButton = document.getElementById("submit");
const resultSection = document.getElementById("result");
let rubric = { criteria: [] };
let given = { levels: {}, files: [] };
let finished = false;

function complete() {
  return given.files.length > 0 && rubric.criteria.length > 0 && rubric.criteria.every(({ id }) => Number.isInteger(given.levels[id]));
}

function refresh() {
  submitButton.disabled = finished || !complete();
}

function choose(criterionId, index) {
  given = { ...given, levels: { ...given.levels, [criterionId]: index } };
  activity("rate");
  refresh();
}

function levelOption(criterion, level, index) {
  const input = document.createElement("input");
  input.type = "radio";
  input.name = criterion.id;
  input.value = String(index);
  input.checked = given.levels[criterion.id] === index;
  input.addEventListener("change", () => choose(criterion.id, index));
  const label = document.createElement("label");
  label.className = "level";
  label.append(input, document.createTextNode(level.description));
  return label;
}

function criterionGroup(criterion) {
  const group = document.createElement("fieldset");
  group.dataset.testid = `criterion-${criterion.id}`;
  const legend = document.createElement("legend");
  legend.textContent = criterion.title;
  group.append(legend, ...criterion.levels.map((level, index) => levelOption(criterion, level, index)));
  return group;
}

function showCriteria() {
  const visible = given.files.length > 0 && rubric.criteria.length > 0;
  waitingNote.hidden = visible;
  criteriaForm.hidden = !visible;
  submitButton.hidden = !visible;
  criteriaForm.replaceChildren(...(visible ? rubric.criteria.map(criterionGroup) : []));
  refresh();
  resize();
}

onInit((message) => {
  rubric = message.rubric ?? { criteria: [] };
  given = { levels: message.state?.levels ?? {}, files: message.state?.files ?? [] };
  showCriteria();
});

onFilesReady((message) => {
  given = { ...given, files: Array.isArray(message.files) ? message.files : [] };
  showCriteria();
});

onGetState(() => given);

onShowFeedback((message) => {
  finished = true;
  criteriaForm.querySelectorAll("input").forEach((input) => {
    input.disabled = true;
  });
  document.getElementById("feedback").textContent = message.feedback ?? "";
  resultSection.hidden = false;
  refresh();
  resize();
});

submitButton.addEventListener("click", () => {
  if (!complete() || finished) {
    return;
  }
  submit(given);
});

ready(CONTRACT);
