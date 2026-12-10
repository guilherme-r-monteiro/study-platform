import { call } from "../api.js";
import { showItem } from "../item-view.js";
import { renderEmptySection } from "../router.js";
import { activeContext, deviceKind } from "../state.js";

const TITLE = "Item";
const CONTEXTS = ["test", "practice"];
const DEFAULT_CONTEXT = "practice";
const NOT_FOUND_STATUS = 404;
const LOAD_FAILED = "The item did not load.";

function element(tag, className, ...children) {
  const node = document.createElement(tag);
  node.className = className;
  node.append(...children);
  return node;
}

function contextOf(query) {
  return CONTEXTS.includes(query?.context) ? query.context : DEFAULT_CONTEXT;
}

async function load(main, stage, itemId, context) {
  try {
    const { subject_id: subjectId } = await activeContext();
    if (!subjectId) {
      renderEmptySection(main, "item", TITLE);
      return;
    }
    const opened = await call("open_item", { subject_id: subjectId, item_id: itemId, context, device: deviceKind() });
    showItem(stage, opened.item, { subjectId, sessionId: opened.session_id });
  } catch (error) {
    if (error.status === NOT_FOUND_STATUS) {
      renderEmptySection(main, "item", TITLE);
      return;
    }
    stage.replaceChildren(element("div", "card card-body", element("p", "", LOAD_FAILED)));
  }
}

export function render(main, { item_id: itemId, query }) {
  if (!itemId) {
    renderEmptySection(main, "item", TITLE);
    return;
  }
  const stage = element("div", "study-stage");
  main.replaceChildren(element("div", "page-head", element("div", "", element("h1", "", TITLE))), stage);
  load(main, stage, itemId, contextOf(query));
}
