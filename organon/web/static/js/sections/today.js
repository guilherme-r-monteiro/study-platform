import { button, tagged } from "../lib/dom.js";
import { todaySession } from "../lib/today-session.js";
import { renderEmptySection } from "../router.js";

const TITLE = "Today";
const ITEM_VIEW_MODULE = "../item-view.js";
const LOAD_FAILED = "Today's session did not load.";
const READ_HASH = "#/read/";
const UNITS_LABEL = "Units of this session";
const PRETEST_TITLE = "Pretest: try these before you study the unit";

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

function pretestBanner(onStart) {
  const banner = tagged(element("section", "card card-body stack-sm", element("p", "", element("b", "", PRETEST_TITLE))), "pretest-banner");
  const start = button("Start pretest", "btn btn-primary", "pretest-start", () => {
    banner.remove();
    onStart();
  });
  const skip = button("Skip", "btn", "pretest-skip", () => banner.remove());
  banner.append(element("div", "row", start, skip));
  return banner;
}

function nextFromQueue(_result, queue) {
  return queue.slice(1);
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
    const sessionId = session.session_id;
    if (session.pretest.length > 0) {
      const start = () => playSession(stage, { subjectId, sessionId, items: session.pretest, pickNext: nextFromQueue });
      main.insertBefore(pretestBanner(start), stage);
    }
    playSession(stage, { subjectId, sessionId, items: session.items, pickNext: nextFromServer });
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
