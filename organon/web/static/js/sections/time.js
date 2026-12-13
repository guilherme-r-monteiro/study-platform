import { call } from "../api.js";
import { barChart, formatValue } from "../charts.js";
import { renderEmptySection } from "../router.js";
import { activeContext } from "../state.js";

const TITLE = "Study time";
const LOAD_FAILED = "Study time did not load.";
const PERIODS = [14, 30, 90];
const DEFAULT_PERIOD = 14;
const MINUTES = " min";
const DAY_MS = 86400000;
const MEAN_LABEL = "Mean";
const PLAN_HASH = "#/plan";
const END_PARAM = "to";

function element(tag, className, ...children) {
  const node = document.createElement(tag);
  node.className = className;
  node.append(...children);
  return node;
}

function isoDay(date) {
  const pad = (value) => String(value).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}

function periodBounds(days, endDay) {
  const end = endDay ? new Date(`${endDay}T00:00:00`) : new Date(Date.now() - DAY_MS);
  const start = new Date(end);
  start.setDate(start.getDate() - (days - 1));
  return { from: isoDay(start), to: isoDay(end) };
}

function mean(values) {
  return values.length === 0 ? 0 : values.reduce((sum, value) => sum + value, 0) / values.length;
}

function markTimeRows(table) {
  table.tBodies[0].querySelectorAll("tr").forEach((row) => {
    row.dataset.testid = "time-row";
  });
}

function addMeanRow(table, days) {
  const row = table.tFoot ? table.tFoot.rows[0] : table.createTFoot().insertRow();
  row.dataset.testid = "time-mean";
  const head = document.createElement("th");
  head.scope = "row";
  head.textContent = MEAN_LABEL;
  row.replaceChildren(head);
  row.insertCell().textContent = formatValue(mean(days.map((day) => day.target_minutes)), MINUTES);
  row.insertCell().textContent = formatValue(mean(days.map((day) => day.actual_minutes)), MINUTES);
}

function showDays(result, days) {
  const options = {
    labels: days.map((day) => day.day),
    series: [
      { name: "Target", values: days.map((day) => day.target_minutes) },
      { name: "Actual", values: days.map((day) => day.actual_minutes) },
    ],
    max: Math.max(1, ...days.flatMap((day) => [day.target_minutes, day.actual_minutes])),
    unit: MINUTES,
  };
  const { table } = barChart(result, options, "time-table");
  markTimeRows(table);
  addMeanRow(table, days);
}

function periodSelect(onChange) {
  const select = element("select", "select");
  select.dataset.testid = "time-period";
  select.setAttribute("aria-label", "Period");
  PERIODS.forEach((days) => {
    const option = element("option", "", `Last ${days} days`);
    option.value = String(days);
    select.append(option);
  });
  select.value = String(DEFAULT_PERIOD);
  select.addEventListener("change", () => onChange(Number(select.value)));
  return select;
}

async function loadPeriod(result, ids, days, endDay) {
  try {
    const { from, to } = periodBounds(days, endDay);
    const details = await call("get_time_details", { ...ids, from, to });
    const box = element("div", "stack-sm");
    showDays(box, details.days);
    result.replaceChildren(box);
  } catch {
    result.replaceChildren(element("p", "", LOAD_FAILED));
  }
}

async function load(main, content, endDay) {
  try {
    const active = await activeContext();
    if (!active.subject_id || !active.path_id) {
      renderEmptySection(main, "plan", TITLE);
      return;
    }
    const ids = { subject_id: active.subject_id, path_id: active.path_id };
    const result = element("div", "card card-body");
    content.replaceChildren(periodSelect((days) => loadPeriod(result, ids, days, endDay)), result);
    await loadPeriod(result, ids, DEFAULT_PERIOD, endDay);
  } catch {
    content.replaceChildren(element("div", "card card-body", element("p", "", LOAD_FAILED)));
  }
}

export function render(main, params) {
  const back = element("a", "btn btn-quiet", "Back to Plan");
  back.href = PLAN_HASH;
  const content = element("div", "stack");
  main.replaceChildren(element("div", "page-head", element("div", "", element("h1", "", TITLE)), back), content);
  load(main, content, params.query[END_PARAM] ?? null);
}
