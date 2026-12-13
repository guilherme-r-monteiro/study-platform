import { call } from "../api.js";
import { button, element, formatAt, notice, tagged } from "../lib/dom.js";
import { renderEmptySection } from "../router.js";
import { activeContext } from "../state.js";

const TITLE = "Write";
const MS_PER_SECOND = 1000;
const HISTORY_HASH = "#/history/unit/";
const KINDS = [
  { value: "summary", label: "Summary" },
  { value: "debate", label: "Debate" },
];
const EMPTY_TEXT = "Write something first.";
const SAVE_FAILED = "The text was not saved. Try again.";

function kindSelect() {
  const select = tagged(element("select", "select"), "write-kind");
  select.setAttribute("aria-label", "Kind");
  select.append(...KINDS.map(({ value, label }) => new Option(label, value)));
  return select;
}

function saved(unitId, at) {
  const link = element("a", "btn", "History of this unit");
  link.href = `${HISTORY_HASH}${encodeURIComponent(unitId)}`;
  const note = tagged(element("p", "notice notice-ok", `Saved on ${formatAt(at)}. `, link), "write-saved");
  note.setAttribute("role", "status");
  return note;
}

function form(subjectId, unitId) {
  const select = kindSelect();
  const text = tagged(element("textarea", "textarea"), "write-text");
  text.setAttribute("aria-label", "Text");
  const feedback = element("div", "stack-sm");
  const startedAt = new Date();
  const save = button("Save", "btn btn-primary btn-lg", "write-save", async () => {
    feedback.replaceChildren();
    if (text.value.trim() === "") {
      feedback.append(notice(EMPTY_TEXT));
      return;
    }
    save.disabled = true;
    try {
      const out = await call("submit_written", {
        subject_id: subjectId,
        unit_id: unitId,
        kind: select.value,
        text: text.value,
        started_at: startedAt.toISOString(),
        seconds: (Date.now() - startedAt.getTime()) / MS_PER_SECOND,
      });
      feedback.append(saved(unitId, out.at));
    } catch {
      feedback.append(notice(SAVE_FAILED));
    }
    save.disabled = false;
  });
  return element("section", "card card-body stack-sm", select, text, save, feedback);
}

export async function render(main, { unit_id: unitId }) {
  const { subject_id: subjectId } = await activeContext();
  if (!subjectId) {
    renderEmptySection(main, "write", TITLE);
    return;
  }
  main.replaceChildren(element("div", "page-head", element("div", "", element("h1", "", TITLE))), form(subjectId, unitId));
}
