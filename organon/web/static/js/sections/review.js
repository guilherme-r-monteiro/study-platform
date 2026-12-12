import { call } from "../api.js";
import { renderEmptySection } from "../router.js";
import { activeContext, deviceKind } from "../state.js";

const TITLE = "Review cards";
const ITEM_VIEW_MODULE = "../item-view.js";
const LOAD_FAILED = "The cards did not load.";

function element(tag, className, ...children) {
  const node = document.createElement(tag);
  node.className = className;
  node.append(...children);
  return node;
}

function nextCard(result, queue) {
  return [...queue.slice(1), ...(result.requeued ? [queue[0]] : [])];
}

async function load(main, stage) {
  const itemView = import(ITEM_VIEW_MODULE);
  try {
    const { subject_id: subjectId, path_id: pathId } = await activeContext();
    if (!subjectId || !pathId) {
      renderEmptySection(main, "review", TITLE);
      return;
    }
    const session = await call("get_today", { subject_id: subjectId, device: deviceKind() });
    const cards = session.items.filter((item) => item.self_rated);
    const { playSession } = await itemView;
    playSession(stage, { subjectId, sessionId: session.session_id, items: cards, pickNext: nextCard });
  } catch {
    stage.replaceChildren(element("div", "card card-body", element("p", "", LOAD_FAILED)));
  }
}

export function render(main) {
  const stage = element("div", "study-stage");
  main.replaceChildren(element("div", "page-head", element("div", "", element("h1", "", TITLE))), stage);
  load(main, stage);
}
