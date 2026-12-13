import { call } from "../api.js";
import { barChart, formatValue, lineChart } from "../charts.js";
import { renderEmptySection } from "../router.js";
import { activeContext } from "../state.js";

const TITLE = "Progress";
const LOAD_FAILED = "Progress did not load.";
const PERCENT = "%";
const PERCENT_SCALE = 100;
const WEAK_LIMIT = 5;
const HISTORY_HASH = "#/history/item/";
const KIND_ORDER = ["path", "parent", "unit"];
const NO_REVIEWS = "No reviews yet";
const PRACTICE_TITLE = "Practice metrics";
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

function percent(fraction) {
  return formatValue(fraction * PERCENT_SCALE, PERCENT);
}

function retentionLine(label, fraction, testId) {
  return tagged(element("p", "retention", `${label}: `, element("b", "", fraction === null ? NO_REVIEWS : percent(fraction))), testId);
}

function retention(part) {
  const lines = [retentionLine("Predicted retention today", part.retention_today, "progress-retention-today")];
  if (part.retention_deadline !== null) {
    lines.push(retentionLine("Predicted retention at the deadline", part.retention_deadline, "progress-retention-deadline"));
  }
  return element("div", "stack-sm", ...lines);
}

function confidenceLine(label, count, testId) {
  const share = count.answered === 0 ? NO_REVIEWS : percent(count.correct / count.answered);
  return tagged(element("p", "calibration-row", `${label}: ${count.correct} of ${count.answered} correct (${share})`), testId);
}

function calibrationRows(calibration) {
  return element(
    "div",
    "stack-sm",
    confidenceLine("Sure", calibration.sure, "progress-calibration-sure"),
    confidenceLine("Not sure", calibration.not_sure, "progress-calibration-not-sure"),
  );
}

function weeksChart(part) {
  const box = element("div", "stack-sm");
  if (part.weeks.length === 0) {
    box.append(element("p", "muted", "No answers yet"));
    return box;
  }
  const options = {
    labels: part.weeks.map((week) => week.week),
    series: [{ name: "Score", values: part.weeks.map((week) => week.score * PERCENT_SCALE) }],
    max: PERCENT_SCALE,
    unit: PERCENT,
  };
  barChart(box, options, "progress-week-table");
  return box;
}

function weakList(weakPoints) {
  const list = tagged(element("div", "stack-sm"), "progress-weak");
  list.append(element("h3", "", "Weak points"));
  if (weakPoints.length === 0) {
    list.append(element("p", "muted", "No weak points yet"));
    return list;
  }
  const items = weakPoints.map((point) => {
    const link = element("a", "", `${point.item_id}: ${point.wrong} wrong of ${point.answered}`);
    link.href = `${HISTORY_HASH}${encodeURIComponent(point.item_id)}`;
    return element("li", "", link);
  });
  list.append(element("ul", "weak-list", ...items));
  return list;
}

function partBlock(part, weakPoints, open) {
  const block = tagged(element("details", "card progress-part"), "progress-part");
  block.open = open;
  const body = element("div", "card-body stack", retention(part), weeksChart(part), calibrationRows(part.calibration));
  if (weakPoints) {
    body.append(weakList(weakPoints));
  }
  block.append(element("summary", "card-head", element("h2", "", part.title)), body);
  return block;
}

function metricBlock(task, metric) {
  const block = element("div", "metric-block", element("h4", "", `${metric.label} (${metric.unit}): target ${metric.target}, ${DIRECTION_TEXT[metric.direction]}`));
  const options = {
    name: metric.label,
    unit: metric.unit,
    target: metric.target,
    times: metric.points.map((point) => point.at),
    values: metric.points.map((point) => point.value),
  };
  lineChart(block, options, { chart: `metric-chart-${task.item_id}-${metric.name}`, table: `metric-table-${task.item_id}-${metric.name}` });
  return block;
}

function practiceBlock(task, series) {
  const body = element("div", "card-body stack", ...series.metrics.map((metric) => metricBlock(task, metric)));
  return element("section", "card", element("div", "card-head", element("h3", "", task.title)), body);
}

async function loadPracticeMetrics(content, ids) {
  try {
    const { tasks } = await call("list_practice_tasks", ids);
    const all = await Promise.all(tasks.map((task) => call("get_metric_series", { subject_id: ids.subject_id, item_id: task.item_id })));
    if (tasks.length > 0) {
      const heading = element("h2", "", PRACTICE_TITLE);
      const blocks = tasks.map((task, index) => practiceBlock(task, all[index]));
      content.append(tagged(element("section", "stack practice-metrics", heading, ...blocks), "practice-metrics"));
    }
  } catch {
    return;
  }
}

function ordered(parts) {
  return [...parts].sort((a, b) => KIND_ORDER.indexOf(a.kind) - KIND_ORDER.indexOf(b.kind));
}

async function load(main, content) {
  try {
    const active = await activeContext();
    if (!active.subject_id || !active.path_id) {
      renderEmptySection(main, "progress", TITLE);
      return;
    }
    const ids = { subject_id: active.subject_id, path_id: active.path_id };
    const [progress, weak] = await Promise.all([call("get_progress", ids), call("get_weak_points", { ...ids, limit: WEAK_LIMIT })]);
    const blocks = ordered(progress.parts).map((part, index) => partBlock(part, part.kind === "path" ? weak.items : null, index === 0));
    content.replaceChildren(...blocks);
    loadPracticeMetrics(content, ids);
  } catch {
    content.replaceChildren(element("div", "card card-body", element("p", "", LOAD_FAILED)));
  }
}

export function render(main) {
  const content = element("div", "stack progress-parts");
  main.replaceChildren(element("div", "page-head", element("div", "", element("h1", "", TITLE))), content);
  load(main, content);
}
