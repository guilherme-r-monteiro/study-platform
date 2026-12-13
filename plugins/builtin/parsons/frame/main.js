import { activity, onGetState, onInit, onShowFeedback, ready, resize, submit } from "./frame-client.js";

const CONTRACT = "item-type@1";
const MAX_INDENT = 8;
const FNV_OFFSET = 2166136261;
const FNV_PRIME = 16777619;
const linesElement = document.getElementById("lines");
const solutionElement = document.getElementById("solution");
const submitButton = document.getElementById("submit");
let lines = [];
let indentable = true;
let itemKey = "";
let placed = [];
let locked = false;

function hashOf(text) {
  return [...text].reduce((hash, char) => Math.imul(hash ^ char.charCodeAt(0), FNV_PRIME) >>> 0, FNV_OFFSET);
}

function shuffled(items) {
  return [...items].sort((a, b) => hashOf(`${itemKey}:${a.line_id}`) - hashOf(`${itemKey}:${b.line_id}`) || a.line_id.localeCompare(b.line_id));
}

function textOf(lineId) {
  return lines.find((line) => line.line_id === lineId)?.text ?? "";
}

function actionButton(label, testid, onClick, disabled = false) {
  const button = document.createElement("button");
  button.type = "button";
  button.textContent = label;
  button.dataset.testid = testid;
  button.disabled = locked || disabled;
  button.addEventListener("click", () => {
    onClick();
    activity("edit");
    render();
  });
  return button;
}

function codeBlock(lineId, indent) {
  const code = document.createElement("pre");
  code.className = "code";
  code.tabIndex = 0;
  code.style.paddingInlineStart = `${indent * 2}ch`;
  code.textContent = textOf(lineId);
  return code;
}

function grip(lineId) {
  const handle = document.createElement("button");
  handle.type = "button";
  handle.className = "grip";
  handle.textContent = "⠿";
  handle.setAttribute("aria-label", `Drag ${textOf(lineId)}`);
  handle.disabled = locked;
  handle.addEventListener("pointerdown", (event) => startDrag(event, lineId, handle));
  return handle;
}

function lineItem(lineId, parts) {
  const item = document.createElement("li");
  item.className = "line";
  item.dataset.lineId = lineId;
  item.append(...parts);
  return item;
}

function poolItem(line) {
  return lineItem(line.line_id, [
    grip(line.line_id),
    codeBlock(line.line_id, 0),
    actionButton("Add", `parsons-add-${line.line_id}`, () => {
      placed = [...placed, { line_id: line.line_id, indent: 0 }];
    }),
  ]);
}

function changeIndent(lineId, delta) {
  placed = placed.map((entry) => (entry.line_id === lineId ? { ...entry, indent: Math.min(MAX_INDENT, Math.max(0, entry.indent + delta)) } : entry));
}

function indentButtons(entry) {
  return indentable
    ? [
        actionButton("←", `parsons-outdent-${entry.line_id}`, () => changeIndent(entry.line_id, -1), entry.indent === 0),
        actionButton("→", `parsons-indent-${entry.line_id}`, () => changeIndent(entry.line_id, 1), entry.indent === MAX_INDENT),
      ]
    : [];
}

function solutionItem(entry) {
  const item = lineItem(entry.line_id, [
    grip(entry.line_id),
    codeBlock(entry.line_id, indentable ? entry.indent : 0),
    ...indentButtons(entry),
    actionButton("Remove", `parsons-remove-${entry.line_id}`, () => {
      placed = placed.filter((other) => other.line_id !== entry.line_id);
    }),
  ]);
  item.dataset.testid = `parsons-solution-line-${entry.line_id}`;
  return item;
}

function render() {
  const unplaced = shuffled(lines).filter((line) => !placed.some((entry) => entry.line_id === line.line_id));
  linesElement.replaceChildren(...unplaced.map(poolItem));
  solutionElement.replaceChildren(...placed.map(solutionItem));
  resize();
}

function insertionIndex(clientY) {
  const rows = [...solutionElement.children];
  const index = rows.findIndex((row) => clientY < row.getBoundingClientRect().top + row.getBoundingClientRect().height / 2);
  return index === -1 ? rows.length : index;
}

function inside(element, x, y) {
  const box = element.getBoundingClientRect();
  return x >= box.left && x <= box.right && y >= box.top && y <= box.bottom;
}

function dropped(lineId, x, y) {
  const without = placed.filter((entry) => entry.line_id !== lineId);
  if (inside(solutionElement, x, y)) {
    const current = placed.find((entry) => entry.line_id === lineId) ?? { line_id: lineId, indent: 0 };
    const index = Math.min(insertionIndex(y), without.length);
    placed = [...without.slice(0, index), current, ...without.slice(index)];
  } else if (inside(linesElement, x, y)) {
    placed = without;
  }
}

function startDrag(event, lineId, handle) {
  event.preventDefault();
  const row = handle.closest(".line");
  row.classList.add("dragging");
  handle.setPointerCapture(event.pointerId);
  const finish = (upEvent) => {
    handle.removeEventListener("pointerup", finish);
    handle.removeEventListener("pointercancel", finish);
    row.classList.remove("dragging");
    if (upEvent.type === "pointerup") {
      dropped(lineId, upEvent.clientX, upEvent.clientY);
      activity("drag");
    }
    render();
  };
  handle.addEventListener("pointerup", finish);
  handle.addEventListener("pointercancel", finish);
}

onInit((message) => {
  document.getElementById("prompt").textContent = message.body?.prompt ?? "";
  lines = message.body?.lines ?? [];
  indentable = message.body?.indent !== false;
  itemKey = message.item_id ?? message.body?.prompt ?? "";
  placed = message.state?.order ?? [];
  render();
});
onGetState(() => ({ order: placed }));
onShowFeedback((message) => {
  locked = true;
  submitButton.disabled = true;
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
submitButton.addEventListener("click", () => submit({ order: placed }));

ready(CONTRACT);
