import { call } from "../api.js";
import { showItem } from "../item-view.js";
import { renderEmptySection } from "../router.js";
import { activeContext, deviceKind } from "../state.js";

const TITLE = "Practice";
const LOAD_FAILED = "The practice tasks did not load.";
const START_FAILED = "The task did not start.";
const NO_TASKS = "No practice tasks in this path";
const NEVER = "Not done yet";
const DATE_LENGTH = 10;
const DIRECTION_TEXT = { higher: "higher is better", lower: "lower is better" };

function element(tag, className, ...children) {
  const node = document.createElement(tag);
  node.className = className;
  node.append(...children);
  return node;
}

function tagged(node, testId) {
  node.dataset.testid = testId;
  return node;
}

function metricLine(metric) {
  return element("li", "", `${metric.label}: target ${metric.target} ${metric.unit} (${DIRECTION_TEXT[metric.direction]})`);
}

function lastSession(task) {
  return task.last_at === null ? NEVER : `Last session: ${task.last_at.slice(0, DATE_LENGTH)}`;
}

function taskCard(task, start) {
  const button = element("button", "btn btn-primary", "Start");
  button.type = "button";
  button.dataset.testid = `practice-start-${task.item_id}`;
  button.addEventListener("click", () => start(task, button));
  const body = element(
    "div",
    "card-body stack",
    element("h2", "", task.title),
    element("p", "muted", `${task.minutes} minutes`),
    element("ul", "metric-list", ...task.metrics.map(metricLine)),
    element("p", "muted", lastSession(task)),
    element("div", "row", button),
  );
  return tagged(element("section", "card", body), `practice-task-${task.item_id}`);
}

function note(text) {
  const message = element("p", "notice notice-warn", text);
  message.setAttribute("role", "alert");
  return message;
}

async function startTask(stage, ids, reload, task, button) {
  button.disabled = true;
  try {
    const started = await call("start_practice", { ...ids, item_id: task.item_id, device: deviceKind() });
    stage.replaceChildren();
    await showItem(stage, started.item, { subjectId: ids.subject_id, sessionId: started.session_id, onDone: reload });
  } catch {
    button.disabled = false;
    button.after(note(START_FAILED));
  }
}

async function load(main, stage) {
  try {
    const active = await activeContext();
    if (!active.subject_id || !active.path_id) {
      renderEmptySection(main, "practice", TITLE);
      return;
    }
    const ids = { subject_id: active.subject_id, path_id: active.path_id };
    const reload = () => load(main, stage);
    const { tasks } = await call("list_practice_tasks", ids);
    const start = (task, button) => startTask(stage, ids, reload, task, button);
    stage.replaceChildren(...(tasks.length === 0 ? [element("p", "muted", NO_TASKS)] : tasks.map((task) => taskCard(task, start))));
  } catch {
    stage.replaceChildren(element("div", "card card-body", element("p", "", LOAD_FAILED)));
  }
}

export function render(main) {
  const stage = element("div", "stack practice-stage");
  main.replaceChildren(element("div", "page-head", element("div", "", element("h1", "", TITLE))), stage);
  load(main, stage);
}
