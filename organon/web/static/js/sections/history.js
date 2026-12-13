import { call } from "../api.js";
import { element, formatAt, tagged } from "../lib/dom.js";
import { renderErrorTimeline } from "../inputs/audio-errors.js";
import { fileMediaNode, kindOf } from "../lib/file-media.js";
import { renderMarkdown } from "../render.js";
import { renderEmptySection } from "../router.js";
import { activeContext } from "../state.js";

const TITLE = "History";
const PERCENT = 100;
const MAX_COMPARED = 2;
const SOURCE_HASH = "#/source/";
const READ_HASH = "#/read/";
const ITEM_HISTORY_HASH = "#/history/item/";
const LOAD_FAILED = "The history did not load.";
const CONFIDENCE_LABELS = { sure: "Sure", not_sure: "Not sure" };

function contentText(entry) {
  const { text, transcript, selected, rating, marked, idea_count: ideaCount } = entry.content;
  if (text || transcript) {
    return text || transcript;
  }
  if (Array.isArray(selected)) {
    return `Selected: ${selected.join(", ")}`;
  }
  if (rating !== undefined) {
    return `Rating: ${rating}`;
  }
  return Array.isArray(marked) ? `Marked ${marked.length} of ${ideaCount} idea units` : "";
}

function gradeText(grade) {
  return `${grade.grader}: ${Math.round(grade.score * PERCENT)}%`;
}

function percentText(grade) {
  return `${Math.round(grade.score * PERCENT)}%`;
}

function criteriaList(grade) {
  const rows = Array.isArray(grade.criteria) ? grade.criteria : [];
  return element("ul", "list", ...rows.map((row) => element("li", "", `${row.criterion}: ${row.level}`)));
}

function gradeBlock(grade, testid, title) {
  const head = element("p", "feedback-title", `${title}: `, element("span", "num", percentText(grade)));
  const parts = [head, criteriaList(grade)];
  if (grade.comment) {
    const comment = element("div", "history-comment");
    renderMarkdown(comment, grade.comment);
    parts.push(comment);
  }
  return tagged(element("section", "card card-body stack-sm grade-block", ...parts), testid);
}

function gradeBlocks(entry) {
  const self = entry.grades.find((grade) => grade.grader === "self" && Array.isArray(grade.criteria));
  const agent = entry.grades.find((grade) => grade.grader === "agent");
  const blocks = [self ? gradeBlock(self, "grade-self", "Self-grade") : null, agent ? gradeBlock(agent, "grade-agent", "Agent grade") : null];
  return blocks.some(Boolean) ? [element("div", "grade-columns", ...blocks.filter(Boolean))] : [];
}

function mediaBlock(entry) {
  return entry.files.length > 0 ? [tagged(element("div", "stack-sm history-media", ...entry.files.map(fileMediaNode)), "input-media")] : [];
}

function audioErrorsOf(entry) {
  const grade = entry.grades.find((candidate) => Array.isArray(candidate.steps?.errors));
  const recording = entry.files.find((file) => kindOf(file.media_type) === "audio");
  return grade && recording ? { errors: grade.steps.errors, audioUrl: recording.url } : null;
}

function timelineBlock(entry) {
  const found = audioErrorsOf(entry);
  if (!found || found.errors.length === 0) {
    return [];
  }
  const holder = element("div", "stack-sm");
  renderErrorTimeline(holder, { audioUrl: found.audioUrl, duration_s: null, errors: found.errors });
  return [holder];
}

function sourceLink(entry) {
  const link = element("a", "small", "Source");
  const { item_id: itemId, unit_id: unitId } = entry.source_link;
  link.href = itemId ? `${SOURCE_HASH}${encodeURIComponent(itemId)}` : `${READ_HASH}${encodeURIComponent(unitId)}`;
  return link;
}

function summary(entry) {
  const chips = [...entry.grades.map(gradeText), entry.confidence ? CONFIDENCE_LABELS[entry.confidence] : null]
    .filter(Boolean)
    .map((text) => element("span", "chip num", text));
  return [
    element("b", "small", `${formatAt(entry.at)} · ${entry.kind} · ${entry.context}`),
    element("p", "history-content", contentText(entry)),
    element("div", "row", ...chips),
    sourceLink(entry),
  ];
}

function entryRow(entry, onToggle) {
  const box = element("input", "");
  box.type = "checkbox";
  box.addEventListener("change", () => onToggle(entry, box));
  const compare = tagged(element("label", "check", box, element("span", "", "Compare")), "history-compare");
  const parts = [...summary(entry), ...mediaBlock(entry), ...timelineBlock(entry), ...gradeBlocks(entry), compare];
  return tagged(element("article", "card card-body stack-sm history-entry", ...parts), "history-entry");
}

function pane(entry) {
  const inner = tagged(element("div", "stack-sm", ...summary(entry), ...mediaBlock(entry)), "history-compare");
  return tagged(element("div", "card card-body stack-sm", inner), "history-pane");
}

function comparison(entries) {
  return tagged(element("div", "compare", ...entries.map(pane)), "history-side-by-side");
}

function entryList(inputs) {
  const compared = new Map();
  const slot = element("div", "");
  const boxes = [];
  const refresh = () => {
    const full = compared.size >= MAX_COMPARED;
    boxes.forEach((box) => {
      box.disabled = full && !box.checked;
    });
    slot.replaceChildren(...(full ? [comparison([...compared.values()])] : []));
  };
  const toggle = (entry, box) => {
    compared.delete(entry.input_id);
    if (box.checked) {
      compared.set(entry.input_id, entry);
    }
    refresh();
  };
  const rows = inputs.map((entry) => {
    const row = entryRow(entry, toggle);
    boxes.push(row.querySelector("input"));
    return row;
  });
  return element("div", "stack", ...rows, slot);
}

function weakRow(point) {
  const link = element("a", "", `Item ${point.item_id}`);
  link.href = `${ITEM_HISTORY_HASH}${encodeURIComponent(point.item_id)}`;
  return tagged(element("li", "", element("div", "list-main", link), element("span", "list-meta num", `${point.wrong} / ${point.answered}`)), "weak-row");
}

async function weakPoints(subjectId, pathId, unitId) {
  const { items } = await call("get_weak_points", { subject_id: subjectId, path_id: pathId, unit_id: unitId });
  const body = items.length > 0 ? element("ul", "list", ...items.map(weakRow)) : element("p", "muted card-body", "No weak points.");
  return tagged(element("section", "card", element("div", "card-head", element("h2", "", "Weak points")), body), "weak-points");
}

export async function render(main, { item_id: itemId, unit_id: unitId }) {
  const { subject_id: subjectId, path_id: pathId } = await activeContext();
  if (!subjectId) {
    renderEmptySection(main, "history", TITLE);
    return;
  }
  const head = element("div", "page-head", element("div", "", element("h1", "", TITLE)));
  main.replaceChildren(head);
  try {
    const scope = itemId ? { item_id: itemId } : { unit_id: unitId };
    const { inputs } = await call("get_input_history", { subject_id: subjectId, ...scope });
    main.append(inputs.length > 0 ? entryList(inputs) : element("p", "muted", "No inputs yet."));
    if (unitId && pathId) {
      main.append(await weakPoints(subjectId, pathId, unitId));
    }
  } catch {
    main.append(element("div", "card card-body", element("p", "", LOAD_FAILED)));
  }
}
