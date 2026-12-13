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
