const SVG_NS = "http://www.w3.org/2000/svg";
const DECIMALS = 1;
const BAR_WIDTH = 22;
const BAR_GAP = 4;
const GROUP_GAP = 18;
const LEFT_MARGIN = 40;
const TOP_MARGIN = 12;
const PLOT_HEIGHT = 160;
const LABEL_BAND = 44;
const GRID_STEPS = 4;
const AXIS_LABEL_OFFSET = 6;
const LABEL_ROTATION = -35;
const SERIES_CLASSES = ["s1", "s2", "s3"];

export function formatValue(value, unit) {
  return `${value.toFixed(DECIMALS)}${unit}`;
}

function svgNode(tag, attributes = {}, text = "") {
  const node = document.createElementNS(SVG_NS, tag);
  Object.entries(attributes).forEach(([name, value]) => node.setAttribute(name, value));
  node.textContent = text;
  return node;
}

function describe({ labels, series, unit }) {
  return series
    .map((entry) => `${entry.name}: ${labels.map((label, index) => `${label} ${formatValue(entry.values[index], unit)}`).join(", ")}`)
    .join("; ");
}

function gridLines(max, unit, width) {
  return Array.from({ length: GRID_STEPS + 1 }, (_, step) => {
    const y = TOP_MARGIN + PLOT_HEIGHT - (PLOT_HEIGHT * step) / GRID_STEPS;
    const value = (max * step) / GRID_STEPS;
    return [
      svgNode("line", { class: "grid-line", x1: LEFT_MARGIN, x2: width, y1: y, y2: y }),
      svgNode("text", { x: LEFT_MARGIN - AXIS_LABEL_OFFSET, y: y + AXIS_LABEL_OFFSET / 2, "text-anchor": "end" }, `${Math.round(value)}${unit === "%" ? "%" : ""}`),
    ];
  }).flat();
}

function bars(options, groupWidth) {
  const { labels, series, max } = options;
  return labels.flatMap((label, index) => {
    const left = LEFT_MARGIN + GROUP_GAP / 2 + index * groupWidth;
    const base = TOP_MARGIN + PLOT_HEIGHT;
    const rects = series.map((entry, position) => {
      const height = (Math.min(Math.max(entry.values[index], 0), max) / max) * PLOT_HEIGHT;
      const x = left + position * (BAR_WIDTH + BAR_GAP);
      return svgNode("rect", { class: `bar-${SERIES_CLASSES[position % SERIES_CLASSES.length]}`, x, y: base - height, width: BAR_WIDTH, height });
    });
    const textX = left + (series.length * (BAR_WIDTH + BAR_GAP)) / 2;
    const text = svgNode("text", { x: textX, y: base + AXIS_LABEL_OFFSET * 3, "text-anchor": "end", transform: `rotate(${LABEL_ROTATION} ${textX} ${base + AXIS_LABEL_OFFSET * 3})` }, label);
    return [...rects, text];
  });
}

function dataTable({ labels, series, unit }, testId) {
  const table = document.createElement("table");
  table.className = "table";
  table.dataset.testid = testId;
  const head = table.createTHead().insertRow();
  ["", ...series.map((entry) => entry.name)].forEach((name) => {
    const cell = document.createElement("th");
    cell.scope = "col";
    cell.textContent = name;
    head.append(cell);
  });
  const body = table.createTBody();
  labels.forEach((label, index) => {
    const row = body.insertRow();
    row.dataset.testid = `${testId}-row`;
    const rowHead = document.createElement("th");
    rowHead.scope = "row";
    rowHead.textContent = label;
    row.append(rowHead);
    series.forEach((entry) => {
      row.insertCell().textContent = formatValue(entry.values[index], unit);
    });
  });
  return table;
}

export function barChart(container, options, tableTestId) {
  const { labels, series, max } = options;
  const groupWidth = series.length * (BAR_WIDTH + BAR_GAP) + GROUP_GAP;
  const width = LEFT_MARGIN + labels.length * groupWidth;
  const height = TOP_MARGIN + PLOT_HEIGHT + LABEL_BAND;
  const svg = svgNode("svg", { class: "chart", viewBox: `0 0 ${width} ${height}`, width, height, role: "img", "aria-label": describe(options) });
  svg.append(...gridLines(max, options.unit, width), ...bars(options, groupWidth));
  const scroll = document.createElement("div");
  scroll.className = "chart-scroll";
  scroll.append(svg);
  const table = dataTable(options, tableTestId);
  const tableBox = document.createElement("div");
  tableBox.className = "table-scroll";
  tableBox.append(table);
  container.append(scroll, tableBox);
  return { svg, table };
}

const LINE_WIDTH = 640;
const LINE_HEIGHT = 220;
const LINE_LEFT = 52;
const LINE_RIGHT = 16;
const LINE_TOP = 28;
const LINE_BOTTOM = 34;
const LINE_STEPS = 4;
const DASH_PATTERN = "6 4";
const POINT_RADIUS = 3.5;
const MANY_POINTS = 30;
const POINT_SPACING = 24;
const PADDING_SHARE = 0.1;
const FLAT_PADDING = 1;
const TICK_DECIMALS = 1;
const DATE_LENGTH = 10;
const MINUTE_LENGTH = 16;

function lineScale(values, target) {
  const all = [...values, target];
  const low = Math.min(...all);
  const high = Math.max(...all);
  const pad = high === low ? FLAT_PADDING : (high - low) * PADDING_SHARE;
  return { low: low - pad, high: high + pad };
}

function plotX(index, count, width) {
  const span = width - LINE_LEFT - LINE_RIGHT;
  return count === 1 ? LINE_LEFT + span / 2 : LINE_LEFT + (span * index) / (count - 1);
}

function plotY(value, scale) {
  const plotHeight = LINE_HEIGHT - LINE_TOP - LINE_BOTTOM;
  return LINE_TOP + plotHeight - ((value - scale.low) / (scale.high - scale.low)) * plotHeight;
}

function tickValue(scale, step) {
  return Number((scale.low + ((scale.high - scale.low) * step) / LINE_STEPS).toFixed(TICK_DECIMALS));
}

function lineGrid(scale, width) {
  return Array.from({ length: LINE_STEPS + 1 }, (_, step) => {
    const y = plotY(tickValue(scale, step), scale);
    return [
      svgNode("line", { class: "grid-line", x1: LINE_LEFT, x2: width - LINE_RIGHT, y1: y, y2: y }),
      svgNode("text", { x: LINE_LEFT - AXIS_LABEL_OFFSET, y: y + AXIS_LABEL_OFFSET / 2, "text-anchor": "end" }, String(tickValue(scale, step))),
    ];
  }).flat();
}

function lineDescription({ name, unit, target, times, values }) {
  const points = times.map((time, index) => `${time.slice(0, DATE_LENGTH)} ${values[index]} ${unit}`).join(", ");
  return `${name}, target ${target} ${unit}. ${points || "No values yet"}`;
}

function linePoints(options, scale, width) {
  const { times, values } = options;
  const coordinates = values.map((value, index) => [plotX(index, values.length, width), plotY(value, scale)]);
  const path = svgNode("path", { class: "metric-line", d: coordinates.map(([x, y], index) => `${index === 0 ? "M" : "L"}${x} ${y}`).join(" ") });
  const dots = coordinates.map(([x, y]) => svgNode("circle", { class: "metric-point", cx: x, cy: y, r: POINT_RADIUS }));
  const labels = dateLabels(times, width);
  return [path, ...dots, ...labels];
}

function dateLabels(times, width) {
  const anchors = times.length > 1 ? [["start", 0], ["end", times.length - 1]] : [["middle", 0]];
  return times.length === 0
    ? []
    : anchors.map(([anchor, index]) =>
        svgNode("text", { x: plotX(index, times.length, width), y: LINE_HEIGHT - AXIS_LABEL_OFFSET, "text-anchor": anchor }, times[index].slice(0, DATE_LENGTH)),
      );
}

function lineTable({ name, unit, times, values }, testId) {
  const table = document.createElement("table");
  table.className = "table";
  table.dataset.testid = testId;
  const head = table.createTHead().insertRow();
  ["When", `${name} (${unit})`].forEach((text) => {
    const cell = document.createElement("th");
    cell.scope = "col";
    cell.textContent = text;
    head.append(cell);
  });
  const body = table.createTBody();
  values.forEach((value, index) => {
    const row = body.insertRow();
    const when = document.createElement("th");
    when.scope = "row";
    when.textContent = times[index].slice(0, MINUTE_LENGTH).replace("T", " ");
    row.append(when);
    row.insertCell().textContent = `${value} ${unit}`;
  });
  return table;
}

export function lineChart(container, options, testIds) {
  const { values, target, unit, name } = options;
  const many = values.length > MANY_POINTS;
  const width = many ? LINE_LEFT + LINE_RIGHT + values.length * POINT_SPACING : LINE_WIDTH;
  const scale = lineScale(values, target);
  const svg = svgNode("svg", { class: "chart chart-line", viewBox: `0 0 ${width} ${LINE_HEIGHT}`, role: "img", "aria-label": lineDescription(options) });
  if (many) {
    svg.style.width = `${width}px`;
  }
  const targetY = plotY(target, scale);
  const targetLine = svgNode("line", { class: "target-line", "data-target-line": "", "stroke-dasharray": DASH_PATTERN, x1: LINE_LEFT, x2: width - LINE_RIGHT, y1: targetY, y2: targetY });
  const axisLabel = svgNode("text", { class: "axis-label", x: LINE_LEFT, y: LINE_TOP - AXIS_LABEL_OFFSET / 2 }, `${name} (${unit})`);
  svg.append(...lineGrid(scale, width), targetLine, ...linePoints(options, scale, width), axisLabel);
  svg.dataset.testid = testIds.chart;
  const scroll = document.createElement("div");
  scroll.className = "chart-scroll";
  scroll.append(svg);
  const tableBox = document.createElement("div");
  tableBox.className = "table-scroll";
  tableBox.append(lineTable(options, testIds.table));
  container.append(scroll, tableBox);
  return { svg };
}
