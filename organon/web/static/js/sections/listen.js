import { call } from "../api.js";
import { createPlayer } from "../player.js";
import { renderMarkdown } from "../render.js";
import { renderEmptySection } from "../router.js";
import { activeContext } from "../state.js";

const SECTION = "listen";
const TITLE = "Listen";
const LIST_LIMIT = 200;
const NOT_READY = "Speech is not ready";
const LOAD_FAILED = "The narrations did not load.";
const FALLBACK_TITLE = "Narration";
const SECONDS_PER_MINUTE = 60;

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

function length(seconds) {
  const whole = Math.round(seconds);
  return `${Math.floor(whole / SECONDS_PER_MINUTE)}:${String(whole % SECONDS_PER_MINUTE).padStart(2, "0")}`;
}

async function itemTitle(subjectId, narration) {
  const { body } = await call("get_item", { subject_id: subjectId, item_id: narration.item_id });
  return body.prompt || body.front || FALLBACK_TITLE;
}

async function unitTitle(subjectId, narration) {
  const unit = await call("get_unit", { subject_id: subjectId, unit_id: narration.unit_id, format: "text" });
  return unit.title;
}

async function titleOf(subjectId, narration) {
  try {
    return await (narration.item_id ? itemTitle(subjectId, narration) : unitTitle(subjectId, narration));
  } catch (error) {
    console.warn("narration title did not load", { narrationId: narration.narration_id, error });
    return FALLBACK_TITLE;
  }
}

function row(narration, title) {
  const status = narration.speech_url
    ? element("span", "listen-length num", length(narration.seconds), " ▶")
    : tagged(element("span", "muted small", NOT_READY), "listen-row-not-ready");
  const link = tagged(element("a", "card card-body listen-row", element("b", "", title), status), "listen-row");
  link.href = `#/listen/${encodeURIComponent(narration.narration_id)}`;
  return link;
}

function heading() {
  return element("div", "page-head", element("div", "", element("h1", "", TITLE)));
}

function sourceHref(narration) {
  return narration.item_id ? `#/source/${encodeURIComponent(narration.item_id)}` : `#/read/${encodeURIComponent(narration.source_link.unit_id)}`;
}

function showPlayer(main, subjectId, narration, title) {
  const text = tagged(element("article", "card card-body reader"), "listen-text");
  renderMarkdown(text, narration.text);
  const source = tagged(element("a", "btn", "Source"), "listen-source");
  source.href = sourceHref(narration);
  const back = element("a", "btn", "All narrations");
  back.href = `#/${SECTION}`;
  const parts = [element("div", "page-head", element("div", "", element("h1", "", title)))];
  if (narration.speech_url) {
    const player = tagged(element("section", "player player-inline listen-player"), "listen-player");
    player.setAttribute("aria-label", "Playback");
    createPlayer(player, {
      src: narration.speech_url,
      positionKey: narration.narration_id,
      title,
      seconds: narration.seconds,
    });
    parts.push(player);
  } else {
    parts.push(tagged(element("p", "card card-body", NOT_READY), "listen-not-ready"));
  }
  parts.push(text, element("div", "row", source, back));
  main.replaceChildren(...parts);
}

async function loadList(main, context) {
  const { narrations } = await call("list_narrations", { subject_id: context.subject_id, path_id: context.path_id, limit: LIST_LIMIT });
  if (narrations.length === 0) {
    renderEmptySection(main, SECTION, TITLE);
    return;
  }
  const titles = await Promise.all(narrations.map((narration) => titleOf(context.subject_id, narration)));
  const list = tagged(element("div", "stack", ...narrations.map((narration, index) => row(narration, titles[index]))), "listen-list");
  main.replaceChildren(heading(), list);
}

async function loadPlayer(main, context, narrationId) {
  const narration = await call("get_narration", { subject_id: context.subject_id, narration_id: narrationId });
  showPlayer(main, context.subject_id, narration, await titleOf(context.subject_id, narration));
}

async function load(main, narrationId) {
  try {
    const context = await activeContext();
    if (!context.subject_id || !context.path_id) {
      renderEmptySection(main, SECTION, TITLE);
      return;
    }
    await (narrationId ? loadPlayer(main, context, narrationId) : loadList(main, context));
  } catch (error) {
    if (error.status === 404) {
      renderEmptySection(main, SECTION, TITLE);
      return;
    }
    console.warn("listen section did not load", { error });
    main.replaceChildren(element("div", "card card-body", element("p", "", LOAD_FAILED)));
  }
}

export function render(main, params) {
  load(main, params?.narration_id);
}
