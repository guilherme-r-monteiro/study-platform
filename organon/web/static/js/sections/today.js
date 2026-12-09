import { todaySession } from "../lib/today-session.js";
import { renderEmptySection } from "../router.js";

const TITLE = "Today";
const ITEM_VIEW_MODULE = "../item-view.js";
const LOAD_FAILED = "Today's session did not load.";
const READ_HASH = "#/read/";
const UNITS_LABEL = "Units of this session";

function element(tag, className, ...children) {
  const node = document.createElement(tag);
  node.className = className;
  node.append(...children);
  return node;
}

function readLinks(items) {
  const units = [...new Set(items.map((item) => item.unit_id))];
  const links = units.map((unitId, index) => {
    const link = element("a", "btn", `Read unit ${index + 1}`);
    link.href = `${READ_HASH}${encodeURIComponent(unitId)}`;
    link.dataset.testid = "read-unit";
    return link;
  });
  const nav = element("nav", "row read-units", ...links);
  nav.setAttribute("aria-label", UNITS_LABEL);
  return nav;
}

function nextFromServer(result, queue) {
  const next = result.next_item;
  return next ? [next, ...queue.slice(1).filter((item) => item.item_id !== next.item_id)] : [];
}

async function load(main, stage) {
  const itemView = import(ITEM_VIEW_MODULE);
  try {
    const { subjectId, session } = await todaySession();
    if (!session) {
      renderEmptySection(main, "today", TITLE);
      return;
    }
    const { playSession } = await itemView;
    playSession(stage, { subjectId, sessionId: session.session_id, items: session.items, pickNext: nextFromServer });
    if (session.items.length > 0) {
      main.append(readLinks(session.items));
    }
  } catch {
    stage.replaceChildren(element("div", "card card-body", element("p", "", LOAD_FAILED)));
  }
}

export function render(main) {
  const stage = element("div", "study-stage");
  main.replaceChildren(element("div", "page-head", element("div", "", element("h1", "", TITLE))), stage);
  load(main, stage);
}
