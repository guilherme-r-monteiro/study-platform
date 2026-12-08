import { call } from "../api.js";
import { activeContext } from "../state.js";

const PAGE_LIMIT = 100;
const BYTES_PER_KB = 1024;
const BYTES_PER_MB = BYTES_PER_KB * BYTES_PER_KB;
const HASH_LENGTH = 12;
const WEB_PROTOCOLS = ["http:", "https:"];
const MEDIA_LOCATOR_KEY = "start_s";
const NO_SUBJECT = "No subject yet. Ask the agent to add sources.";
const NO_SOURCES = "No sources yet. Ask the agent to add sources.";
const LOAD_FAILED = "The sources did not load.";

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

function message(text) {
  return element("div", "card card-body", element("p", "", text));
}

function link(href, text, className) {
  const anchor = element("a", className, text);
  anchor.href = href;
  return anchor;
}

function isWebUrl(url) {
  return URL.canParse(url) && WEB_PROTOCOLS.includes(new URL(url).protocol);
}

function originPlace(source) {
  if (!source.origin_url) {
    return element("span", "", source.origin_path ?? "");
  }
  if (!isWebUrl(source.origin_url)) {
    return element("span", "", source.origin_url);
  }
  const anchor = link(source.origin_url, source.origin_url, "origin-link");
  anchor.rel = "noopener";
  return anchor;
}

function entryDate(enteredAt) {
  const time = element("time", "", new Date(enteredAt).toLocaleDateString(undefined, { dateStyle: "medium" }));
  time.dateTime = enteredAt;
  return time;
}

function shortHash(sha256) {
  const code = element("code", "", sha256.slice(0, HASH_LENGTH));
  code.title = sha256;
  return code;
}

function sizeText(bytes) {
  if (bytes < BYTES_PER_MB) {
    return `${Math.ceil(bytes / BYTES_PER_KB)} KB`;
  }
  return `${(bytes / BYTES_PER_MB).toFixed(1)} MB`;
}

function origin(source) {
  const rows = [
    ["From", originPlace(source)],
    ["Added", entryDate(source.entered_at)],
    ["Hash", source.sha256 && shortHash(source.sha256)],
    ["Size", source.bytes !== null && sizeText(source.bytes)],
    ["License", source.license_note],
  ];
  const cells = rows
    .filter(([, value]) => value)
    .flatMap(([name, value]) => [element("dt", "muted", name), element("dd", "", value)]);
  return tagged(element("dl", "origin small", ...cells), "source-origin");
}

function unitLinks(unit) {
  const id = encodeURIComponent(unit.unit_id);
  const links = [link(`#/read/${id}`, "Read", "unit-link")];
  if (MEDIA_LOCATOR_KEY in unit.locator_start) {
    links.push(link(`#/watch/${id}`, "Watch", "unit-link"));
  }
  return links;
}

function leaf(unit) {
  const row = element(
    "div",
    "leaf-row",
    element("span", "grow", unit.title),
    element("span", "size", `${unit.minutes} min`),
    ...unitLinks(unit),
  );
  return tagged(element("li", "", row), "unit-leaf");
}

function branch(unit) {
  const summary = element("summary", "", element("span", "grow", unit.title));
  return element("li", "", element("details", "", summary, element("ul", "", ...unit.children.map(unitNode))));
}

function unitNode(unit) {
  return unit.children.length ? branch(unit) : leaf(unit);
}

function sourceCard(source, units) {
  const head = element(
    "div",
    "card-head",
    element("h2", "source-title", source.title),
    element("span", "chip", source.type),
    element("span", "chip", source.language),
    tagged(element("span", "chip", source.ingest_state), "ingest-state"),
  );
  const body = element("div", "card-body stack-sm", origin(source), element("ul", "tree", ...units.map(unitNode)));
  const card = tagged(element("section", "card", head, body), "source");
  card.dataset.sourceId = source.source_id;
  return card;
}

async function allSources(subjectId) {
  const sources = [];
  let cursor = null;
  do {
    const page = await call("list_sources", { subject_id: subjectId, limit: PAGE_LIMIT, cursor });
    sources.push(...page.sources);
    cursor = page.next_cursor;
  } while (cursor);
  return sources;
}

async function sourceCards(subjectId) {
  const sources = await allSources(subjectId);
  return Promise.all(
    sources.map(async (source) => {
      const { units } = await call("get_outline", { subject_id: subjectId, source_id: source.source_id });
      return sourceCard(source, units);
    }),
  );
}

async function content() {
  const { subject_id: subjectId } = await activeContext();
  if (!subjectId) {
    return [tagged(message(NO_SUBJECT), "empty-corpus")];
  }
  const cards = await sourceCards(subjectId);
  return cards.length ? cards : [tagged(message(NO_SOURCES), "empty-corpus")];
}

async function fill(list) {
  try {
    list.replaceChildren(...(await content()));
  } catch {
    list.replaceChildren(message(LOAD_FAILED));
  }
}

export function render(main) {
  main.classList.add("fam-setup");
  const list = element("div", "stack");
  main.replaceChildren(element("div", "page-head", element("div", "", element("h1", "", "Corpus"))), list);
  fill(list);
}
