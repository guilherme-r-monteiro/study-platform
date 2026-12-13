import { call } from "../api.js";
import { barChart, formatValue } from "../charts.js";
import { renderEmptySection } from "../router.js";
import { activeContext } from "../state.js";

const TITLE = "Plan";
const LOAD_FAILED = "The plan did not load.";
const TIME_FAILED = "Study time did not load.";
const MINUTES = " min";
const PERCENT_SCALE = 100;
const HISTORY_DAYS = 14;
const TASK_LABELS = {
  item_review: "Review items",
  unit_recall: "Recall unit",
  new_unit: "New unit",
  new_items: "New items",
  practice_task: "Practice task",
};

function element(tag, className, ...children) {
  const node = document.createElement(tag);
  node.className = className;
  node.append(...children);
  return node;
}

function tagged(node, testId, data = {}) {
  node.dataset.testid = testId;
  Object.entries(data).forEach(([name, value]) => {
    node.dataset[name] = String(value);
  });
  return node;
}

function isoDay(date) {
  const pad = (value) => String(value).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}

function pastDay(offset) {
  const date = new Date();
  date.setDate(date.getDate() - offset);
  return isoDay(date);
}

function percent(fraction) {
  return Math.round(fraction * PERCENT_SCALE);
}

function deadlineWarning(deadline) {
  const text = `To finish by ${deadline.date}, study ${Math.ceil(deadline.need_minutes)} minutes per day. Your mean of the last ${HISTORY_DAYS} days is ${deadline.actual_mean_minutes} minutes.`;
  const note = tagged(element("p", "plan-alert", text), "deadline-warning", { need: deadline.need_minutes });
  note.setAttribute("role", "alert");
  return note;
}

function deadlineStatus(deadline) {
  return tagged(element("p", "plan-status", `On track for ${deadline.date}: ${deadline.need_minutes} minutes per day needed.`), "deadline-status");
}

function deadlineBlock(deadline) {
  if (deadline === null) {
    return [];
  }
  return [deadline.warning ? deadlineWarning(deadline) : deadlineStatus(deadline)];
}

function retentionBlock(roadmap) {
  const target = percent(roadmap.retention);
  const extra = roadmap.extra_minutes_next_retention;
  const suffix = typeof extra === "number" ? ` +${extra} min per day for ${target + 1}%` : "";
  return tagged(element("p", "plan-retention", `Retention target ${target}%${suffix}`), "retention");
}

function paramNote(note) {
  if (note === null) {
    return [];
  }
  const text = `Default memory parameters in use. Install the optimizer to fit them to your ${note.review_count} reviews: `;
  return [tagged(element("p", "plan-note", text, element("code", "", note.install_command)), "param-note")];
}

function taskRow(task) {
  const label = TASK_LABELS[task.task_kind] ?? task.task_kind;
  const row = element("li", "plan-task", element("span", "plan-task-kind", label), element("span", "plan-task-unit", task.unit_id), element("span", "plan-task-minutes", `${task.minutes}${MINUTES}`));
  return tagged(row, "roadmap-task");
}

function dayBlock(day) {
  const heading = element("h3", "", day.day);
  const sums = element("p", "muted", `${day.planned_minutes}${MINUTES} planned of ${day.available_minutes}${MINUTES} available`);
  const tasks = element("ul", "plan-tasks", ...day.tasks.map(taskRow));
  const block = element("section", "card card-body stack-sm plan-day", heading, sums, tasks);
  return tagged(block, "roadmap-day", { day: day.day, planned: day.planned_minutes, available: day.available_minutes });
}

function timeDetails(days) {
  const box = element("section", "card card-body stack-sm");
  const options = {
    labels: days.map((day) => day.day),
    series: [
      { name: "Target", values: days.map((day) => day.target_minutes) },
      { name: "Actual", values: days.map((day) => day.actual_minutes) },
    ],
    max: Math.max(1, ...days.flatMap((day) => [day.target_minutes, day.actual_minutes])),
    unit: MINUTES,
  };
  box.append(element("h2", "", "Study time"));
  const { table } = barChart(box, options, "time-table");
  table.tBodies[0].querySelectorAll("tr").forEach((row, index) => {
    tagged(row, "time-day", { target: days[index].target_minutes, actual: days[index].actual_minutes });
  });
  return box;
}

async function timeBlock(ids) {
  try {
    const { days } = await call("get_time_details", { ...ids, from: pastDay(HISTORY_DAYS), to: pastDay(1) });
    return timeDetails(days);
  } catch {
    return element("p", "muted", TIME_FAILED);
  }
}

async function load(main, content) {
  try {
    const active = await activeContext();
    if (!active.subject_id || !active.path_id) {
      renderEmptySection(main, "plan", TITLE);
      return;
    }
    const ids = { subject_id: active.subject_id, path_id: active.path_id };
    const [roadmap, time] = await Promise.all([call("get_roadmap", ids), timeBlock(ids)]);
    const days = element("div", "plan-days", ...roadmap.days.map(dayBlock));
    content.replaceChildren(...deadlineBlock(roadmap.deadline), retentionBlock(roadmap), ...paramNote(roadmap.param_note), days, time);
  } catch {
    content.replaceChildren(element("div", "card card-body", element("p", "", LOAD_FAILED)));
  }
}

export function render(main) {
  const content = element("div", "stack");
  main.replaceChildren(element("div", "page-head", element("div", "", element("h1", "", TITLE))), content);
  load(main, content);
}
