import { call } from "../api.js";
import { flagDialog } from "../dialog.js";
import { showItem } from "../item-view.js";
import { button, element, notice, tagged } from "../lib/dom.js";
import { renderEmptySection } from "../router.js";
import { activeContext, deviceKind } from "../state.js";

const TITLE = "Item";
const CONTEXTS = ["test", "practice"];
const TEST_CONTEXT = "test";
const DEFAULT_CONTEXT = "practice";
const NOT_FOUND_STATUS = 404;
const LOAD_FAILED = "The item did not load.";
const FLAG_FAILED = "The flag was not sent. Try again.";
const FLAGGED_TEXT = "Flagged. The item leaves your sessions.";
const NEXT_HASH = "#/today";
const CONFIDENCE_CHOICES = [
  { value: "sure", label: "Sure", testid: "confidence-sure" },
  { value: "not_sure", label: "Not sure", testid: "confidence-not-sure" },
];
const CONFIDENCE_QUESTION = "How sure are you?";

function contextOf(query) {
  return CONTEXTS.includes(query?.context) ? query.context : DEFAULT_CONTEXT;
}

function confidenceControl() {
  let chosen = null;
  const listeners = [];
  const buttons = CONFIDENCE_CHOICES.map(({ value, label, testid }) => {
    const node = button(label, "btn btn-lg", testid, () => {
      chosen = value;
      buttons.forEach((other) => other.setAttribute("aria-pressed", String(other === node)));
      listeners.forEach((listener) => listener());
    });
    node.setAttribute("aria-pressed", "false");
    return node;
  });
  const group = element("div", "row", ...buttons);
  group.setAttribute("role", "group");
  group.setAttribute("aria-label", CONFIDENCE_QUESTION);
  return { element: group, value: () => chosen, onChange: (listener) => listeners.push(listener) };
}

function flagButton(subjectId, itemId, slot) {
  const flag = button("Flag", "btn", "item-flag", async () => {
    const reason = await flagDialog({ title: "Flag this item", reasonLabel: "Reason", sendLabel: "Send", cancelLabel: "Cancel" });
    if (reason === null) {
      return;
    }
    try {
      await call("flag_item", { subject_id: subjectId, item_id: itemId, reason });
      const next = element("a", "btn", "Next item");
      next.href = NEXT_HASH;
      const done = tagged(element("p", "notice notice-ok", FLAGGED_TEXT, " ", next), "flag-done");
      done.setAttribute("role", "status");
      flag.disabled = true;
      slot.replaceChildren(done);
    } catch {
      slot.replaceChildren(notice(FLAG_FAILED));
    }
  });
  return flag;
}

async function load(main, stage, itemId, context) {
  try {
    const { subject_id: subjectId } = await activeContext();
    if (!subjectId) {
      renderEmptySection(main, "item", TITLE);
      return;
    }
    const opened = await call("open_item", { subject_id: subjectId, item_id: itemId, context, device: deviceKind() });
    const flagSlot = element("div", "");
    main.querySelector(".page-head").append(flagButton(subjectId, itemId, flagSlot));
    main.insertBefore(flagSlot, stage);
    const confidence = opened.item.context === TEST_CONTEXT ? confidenceControl() : undefined;
    const onDone = opened.item.accepts_files ? () => { window.location.hash = NEXT_HASH; } : undefined;
    showItem(stage, opened.item, { subjectId, sessionId: opened.session_id, confidence, onDone });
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
