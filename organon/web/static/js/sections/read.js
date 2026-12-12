import { call } from "../api.js";
import { renderMarkdown } from "../render.js";
import { renderEmptySection } from "../router.js";
import { activeContext } from "../state.js";

const TITLE = "Read";
const NOT_FOUND_STATUS = 404;
const LOAD_FAILED = "The unit did not load.";
const PATH_SEPARATOR = " › ";
const RANGE_DASH = "–";
const SECONDS_PER_MINUTE = 60;
const SECONDS_PER_HOUR = 3600;
const PDF_TYPE = "pdf";
const PDF_EXTENSION = /\.pdf$/i;
const FIRST_PAGE = 1;
const OPEN_SOURCE = "Open the source at this page";
const WEB_SCHEME = /^https?:/i;

function element(tag, className, ...children) {
  const node = document.createElement(tag);
  node.className = className;
  node.append(...children);
  return node;
}

function tagged(node, testid) {
  node.dataset.testid = testid;
  return node;
}

function range(prefix, start, end) {
  return end !== undefined && end !== null && String(end) !== String(start) ? `${prefix}${start}${RANGE_DASH}${end}` : `${prefix}${start}`;
}

function twoDigits(value) {
  return String(Math.floor(value)).padStart(2, "0");
}

function clock(totalSeconds) {
  const seconds = Math.max(0, Math.floor(Number(totalSeconds) || 0));
  const minutes = twoDigits((seconds % SECONDS_PER_HOUR) / SECONDS_PER_MINUTE);
  const rest = twoDigits(seconds % SECONDS_PER_MINUTE);
  const hours = Math.floor(seconds / SECONDS_PER_HOUR);
  return hours > 0 ? `${hours}:${minutes}:${rest}` : `${minutes}:${rest}`;
}

export function locatorLabel(locator, ordinal) {
  if (locator?.page !== undefined) {
    return range("p. ", locator.page_label || locator.page, locator.page_end);
  }
  if (locator?.start_s !== undefined) {
    return `${clock(locator.start_s)}${RANGE_DASH}${clock(locator.end_s)}`;
  }
  if (locator?.line_start !== undefined) {
    const prefix = locator.line_end !== undefined && locator.line_end !== locator.line_start ? "lines " : "line ";
    return range(prefix, locator.line_start, locator.line_end);
  }
  if (Array.isArray(locator?.heading_path) && locator.heading_path.length > 0) {
    return locator.heading_path.join(PATH_SEPARATOR);
  }
  if (locator?.spine !== undefined) {
    return `part ${locator.spine}`;
  }
  return `passage ${ordinal}`;
}

function passageBlock(passage) {
  const text = element("div", "passage-text");
  renderMarkdown(text, passage.text);
  const locator = tagged(element("span", "locator", locatorLabel(passage.locator, passage.ordinal)), "passage-locator");
  const block = tagged(element("section", "passage", text, locator), "passage");
  block.dataset.passageId = passage.passage_id;
  block.id = `passage-${passage.passage_id}`;
  return block;
}

function figureBlock(figure) {
  const image = element("img", "");
  image.src = figure.url;
  image.alt = figure.caption || `Figure on page ${figure.page}`;
  image.loading = "lazy";
  const caption = element("figcaption", "muted small", figure.caption || "");
  return tagged(element("figure", "read-figure", image, caption), "figure");
}

function originPlace(source) {
  const url = source.origin_url;
  if (url && WEB_SCHEME.test(url)) {
    const link = element("a", "origin-link", url);
    link.href = url;
    link.target = "_blank";
    link.rel = "noopener";
    return link;
  }
  return element("span", "", url || source.origin_path || "");
}

function entryDate(enteredAt) {
  const time = element("time", "", new Date(enteredAt).toLocaleDateString(undefined, { dateStyle: "medium" }));
  time.dateTime = enteredAt;
  return time;
}

function isPdf(source) {
  return source.type === PDF_TYPE || [source.origin_path, source.origin_url].some((place) => PDF_EXTENSION.test(place || ""));
}

function firstPage(passages) {
  return passages.find((passage) => passage.locator?.page !== undefined)?.locator.page ?? FIRST_PAGE;
}

function openSourceLink(subjectId, unit) {
  const link = tagged(element("a", "btn", OPEN_SOURCE), "open-source");
  link.href = `/media/${encodeURIComponent(subjectId)}/raw/${unit.source.sha256}.pdf#page=${firstPage(unit.passages)}`;
  link.target = "_blank";
  link.rel = "noopener";
  return link;
}

function originCard(subjectId, unit) {
  const { source } = unit;
  const rows = [
    ["Source", source.title],
    ["Type", source.type],
    ["From", originPlace(source)],
    ["Added", entryDate(source.entered_at)],
  ];
  const cells = rows.flatMap(([name, value]) => [element("dt", "muted", name), element("dd", "", value)]);
  const body = element("div", "card-body stack", element("dl", "origin small", ...cells));
  if (isPdf(source)) {
    body.append(openSourceLink(subjectId, unit));
  }
  return tagged(element("section", "card", element("div", "card-head", element("h2", "", "Origin")), body), "read-origin");
}

function show(main, subjectId, unit) {
  const heading = tagged(element("h1", "", unit.title), "read-title");
  const trail = element("p", "muted small", unit.path.join(PATH_SEPARATOR));
  const text = element("article", "card card-body reader read-text", ...unit.passages.map(passageBlock), ...unit.figures.map(figureBlock));
  const layout = element("div", "layout read-layout", text, element("aside", "stack", originCard(subjectId, unit)));
  main.replaceChildren(element("div", "page-head", element("div", "read-heading", heading, trail)), layout);
}

async function load(main, unitId) {
  try {
    const { subject_id: subjectId } = await activeContext();
    if (!subjectId) {
      renderEmptySection(main, "read", TITLE);
      return;
    }
    show(main, subjectId, await call("get_unit", { subject_id: subjectId, unit_id: unitId, format: "passages" }));
  } catch (error) {
    if (error.status === NOT_FOUND_STATUS) {
      renderEmptySection(main, "read", TITLE);
      return;
    }
    main.replaceChildren(element("div", "card card-body", element("p", "", LOAD_FAILED)));
  }
}

export function render(main, { unit_id: unitId }) {
  if (!unitId) {
    renderEmptySection(main, "read", TITLE);
    return;
  }
  load(main, unitId);
}
