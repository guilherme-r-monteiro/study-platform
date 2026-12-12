import { call } from "../api.js";
import { markQuotes } from "../lib/mark-quotes.js";
import { renderMarkdown } from "../render.js";
import { renderEmptySection } from "../router.js";
import { activeContext } from "../state.js";

const FALLBACK_HASH = "#/today";
const SHORT_HASH_LENGTH = 12;
const WEB_SCHEME = /^https?:/i;
const NOT_FOUND_STATUS = 404;
const LOAD_FAILED = "The source did not load.";
const PATH_SEPARATOR = " › ";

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

function backLink() {
  const link = tagged(element("a", "btn", "Back"), "source-back");
  link.href = FALLBACK_HASH;
  link.addEventListener("click", (event) => {
    if (history.length > 1) {
      event.preventDefault();
      history.back();
    }
  });
  return link;
}

function originPlace({ origin_url: url, origin_path: path }) {
  if (!url) {
    return tagged(element("span", "", path ?? ""), "source-origin-path");
  }
  if (!WEB_SCHEME.test(url)) {
    return tagged(element("span", "", url), "source-origin-url");
  }
  const link = tagged(element("a", "origin-link", url), "source-origin-url");
  link.href = url;
  link.target = "_blank";
  link.rel = "noopener";
  return link;
}

function entryDate(enteredAt) {
  const time = element("time", "", new Date(enteredAt).toLocaleDateString(undefined, { dateStyle: "medium" }));
  time.dateTime = enteredAt;
  return tagged(time, "source-entered");
}

function originCard(source) {
  const hash = tagged(element("span", "num", source.sha256.slice(0, SHORT_HASH_LENGTH)), "source-sha");
  hash.title = source.sha256;
  const rows = [
    ["Source", source.title],
    ["Type", source.type],
    ["From", originPlace(source)],
    ["Added", entryDate(source.entered_at)],
    ["Hash", hash],
  ];
  const cells = rows.flatMap(([name, value]) => [element("dt", "muted", name), element("dd", "", value)]);
  const head = element("div", "card-head", element("h2", "", "Origin"));
  const body = element("div", "card-body", element("dl", "origin small", ...cells));
  return tagged(element("section", "card", head, body), "source-origin");
}

function textCard(unit, citations) {
  const text = tagged(element("div", ""), "source-unit-text");
  renderMarkdown(text, unit.text).then(() => markQuotes(text, citations.map((citation) => citation.quote)));
  return element("article", "card card-body", text);
}

function titleBlock(unit) {
  const trail = element("p", "muted small", unit.path.join(PATH_SEPARATOR));
  return tagged(element("div", "source-heading", element("h1", "", unit.title), trail), "source-unit-title");
}

function show(main, { unit, citations }) {
  const layout = element("div", "layout", textCard(unit, citations), element("aside", "stack", originCard(unit.source)));
  main.replaceChildren(element("div", "page-head", titleBlock(unit), backLink()), layout);
}

async function load(main, itemId) {
  try {
    const { subject_id: subjectId } = await activeContext();
    if (!subjectId) {
      renderEmptySection(main, "source", "Source");
      return;
    }
    show(main, await call("get_item_source", { subject_id: subjectId, item_id: itemId }));
  } catch (error) {
    if (error.status === NOT_FOUND_STATUS) {
      renderEmptySection(main, "source", "Source");
      return;
    }
    main.replaceChildren(element("div", "card card-body", element("p", "", LOAD_FAILED)), backLink());
  }
}

export function render(main, { item_id: itemId }) {
  if (!itemId) {
    renderEmptySection(main, "source", "Source");
    return;
  }
  load(main, itemId);
}
