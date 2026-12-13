import { call, readCall } from "../api.js";
import { confirmDialog } from "../dialog.js";
import { button, element, formatDate, notice, tagged } from "../lib/dom.js";
import { createRecorder } from "../recorder.js";
import { renderEmptySection } from "../router.js";
import { activeContext } from "../state.js";

const TITLE = "Recall";
const UPLOAD_ROUTE = "/api/v1/upload_recall_audio";
const RECORDING_NAME = "recall";
const POLL_MS = 2000;
const TICK_MS = 1000;
const MS_PER_SECOND = 1000;
const SECONDS_PER_MINUTE = 60;
const PERCENT = 100;
const PAD = 2;
const RECALL_HASH = "#/recall/";
const MODES = { speak: "spoken", write: "written" };
const READY_TEXT = "Press Record when you are ready.";
const UPLOAD_FAILED = "The recording was not uploaded. Record again.";
const START_FAILED = "The recall did not start.";
const FINISH_FAILED = "The recall was not saved. Try again.";
const TRANSCRIPT_FAILED = "Transcript failed. You can still mark the idea units and finish.";
const TRANSCRIPT_UNREADABLE = "The transcript could not be read.";
const MOVE_TITLE = "Move to unit recall";
const MOVE_TEXT = "Your reviews will follow units instead of cycles. Your existing agenda is kept as the first unit dates.";

function clockText(ms) {
  const total = Math.floor(ms / MS_PER_SECOND);
  const pad = (value) => String(value).padStart(PAD, "0");
  return `${pad(Math.floor(total / SECONDS_PER_MINUTE))}:${pad(total % SECONDS_PER_MINUTE)}`;
}

function wait(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function ideaList(ideaUnits) {
  const labels = ideaUnits.map((unit) => {
    const box = element("input", "");
    box.type = "checkbox";
    box.value = String(unit.index);
    return tagged(element("label", "check", box, element("span", "", unit.text)), "recall-idea");
  });
  return element("section", "card card-body stack-sm", element("h2", "", "Mark what you said"), ...labels);
}

function markedIndices(ideas) {
  return [...ideas.querySelectorAll("input:checked")].map((box) => Number(box.value));
}

function resultText(out) {
  const next = out.next_due ? formatDate(out.next_due) : "not scheduled";
  return `Score: ${Math.round(out.score * PERCENT)}% (${out.marked_count} of ${out.idea_count}). Next recall: ${next}`;
}

async function upload(ctx, recallId, blob) {
  const form = new FormData();
  form.append("subject_id", ctx.subjectId);
  form.append("recall_id", recallId);
  form.append("file", blob, RECORDING_NAME);
  await readCall(fetch(UPLOAD_ROUTE, { method: "POST", body: form }));
}

async function pollTranscript(ctx, recallId, status, transcript) {
  while (status.isConnected) {
    const recall = await call("get_recall", { subject_id: ctx.subjectId, recall_id: recallId });
    if (recall.transcript_state === "done") {
      transcript.textContent = recall.transcript ?? "";
      transcript.hidden = false;
      status.textContent = "Transcript ready.";
      return;
    }
    if (recall.transcript_state === "failed") {
      status.textContent = TRANSCRIPT_FAILED;
      return;
    }
    await wait(POLL_MS);
  }
}

function spokenControls(ctx, recallId, onUploaded) {
  const time = tagged(element("span", "rec-time num", clockText(0)), "recall-time");
  const status = tagged(element("p", "muted", READY_TEXT), "recall-status");
  status.setAttribute("role", "status");
  const transcript = tagged(element("div", "card card-body"), "recall-transcript");
  transcript.hidden = true;
  const recorder = createRecorder({ onDenied: (message) => (status.textContent = message) });
  let startedAt = 0;
  let ticker = null;

  const finishRecording = async () => {
    clearInterval(ticker);
    stop.hidden = true;
    const seconds = (Date.now() - startedAt) / MS_PER_SECOND;
    const blob = await recorder.stop();
    status.textContent = "Uploading…";
    try {
      await upload(ctx, recallId, blob);
    } catch {
      status.textContent = UPLOAD_FAILED;
      record.hidden = false;
      return;
    }
    onUploaded(seconds);
    status.textContent = "Transcribing…";
    pollTranscript(ctx, recallId, status, transcript).catch(() => (status.textContent = TRANSCRIPT_UNREADABLE));
  };

  const beginRecording = async () => {
    if (!(await recorder.start())) {
      return;
    }
    startedAt = Date.now();
    record.hidden = true;
    stop.hidden = false;
    status.textContent = "Recording";
    ticker = setInterval(() => (time.textContent = clockText(Date.now() - startedAt)), TICK_MS);
  };

  const record = button("Record", "btn btn-primary btn-lg", "recall-record", beginRecording);
  const stop = button("Stop", "btn btn-lg", "recall-stop", finishRecording);
  stop.hidden = true;
  return element("section", "card card-body recorder", time, element("div", "row", record, stop), status, transcript);
}

function writtenControls(state) {
  const text = tagged(element("textarea", "textarea"), "recall-text");
  text.setAttribute("aria-label", "Your recall");
  state.text = () => text.value;
  return element("section", "card card-body", text);
}

async function openRecall(panel, ctx, unitId, mode) {
  let recall;
  try {
    recall = await call("start_recall", { subject_id: ctx.subjectId, path_id: ctx.pathId, unit_id: unitId, mode });
  } catch {
    panel.replaceChildren(notice(START_FAILED));
    return;
  }
  const state = { seconds: 0, startedAt: Date.now(), text: () => null };
  const ideas = ideaList(recall.idea_units);
  const result = tagged(element("p", "notice notice-ok"), "recall-result");
  result.hidden = true;
  result.setAttribute("role", "status");
  const finish = button("Finish", "btn btn-primary btn-lg btn-block", "recall-finish", async () => {
    finish.disabled = true;
    const seconds = mode === MODES.write ? (Date.now() - state.startedAt) / MS_PER_SECOND : state.seconds;
    try {
      const out = await call("finish_recall", {
        subject_id: ctx.subjectId,
        recall_id: recall.recall_id,
        marked: markedIndices(ideas),
        text: state.text(),
        seconds,
      });
      ideas.querySelectorAll("input").forEach((box) => (box.disabled = true));
      result.textContent = resultText(out);
      result.hidden = false;
    } catch {
      finish.disabled = false;
      result.textContent = FINISH_FAILED;
      result.hidden = false;
    }
  });
  const input =
    mode === MODES.speak
      ? spokenControls(ctx, recall.recall_id, (seconds) => {
          state.seconds = seconds;
          finish.disabled = false;
        })
      : writtenControls(state);
  finish.disabled = mode === MODES.speak;
  panel.replaceChildren(input, ideas, finish, result);
}

function unitView(main, ctx, unitId) {
  const panel = element("div", "stack");
  const modes = element(
    "div",
    "row",
    button("Speak", "btn", "recall-speak", () => openRecall(panel, ctx, unitId, MODES.speak)),
    button("Write", "btn", "recall-write", () => openRecall(panel, ctx, unitId, MODES.write)),
  );
  main.replaceChildren(element("div", "page-head", element("div", "", element("h1", "", TITLE))), element("div", "stack input-view", modes, panel));
}

function dueRow(unit) {
  const link = element("a", "", unit.title);
  link.href = `${RECALL_HASH}${encodeURIComponent(unit.unit_id)}`;
  return element("li", "", element("div", "list-main", link), element("span", "list-meta num", formatDate(unit.due)));
}

function dueList(units) {
  const body = units.length > 0 ? element("ul", "list", ...units.map(dueRow)) : element("p", "muted card-body", "Nothing is due now.");
  return tagged(element("section", "card", element("div", "card-head", element("h2", "", "Due recalls")), body), "recall-due");
}

function optInBanner(ctx, reload) {
  const start = button(MOVE_TITLE, "btn btn-primary", "unit-recall-start", async () => {
    const confirmed = await confirmDialog({ title: MOVE_TITLE, text: MOVE_TEXT, confirmLabel: "Confirm", cancelLabel: "Cancel" });
    if (confirmed) {
      await call("start_unit_recall", { subject_id: ctx.subjectId });
      reload();
    }
  });
  return tagged(element("section", "card card-body stack-sm", element("p", "", "This subject still reviews by cycles."), start), "unit-recall-banner");
}

async function listView(main, ctx) {
  const state = await call("get_unit_recall_state", { subject_id: ctx.subjectId });
  const due = ctx.pathId ? await call("list_due_recalls", { subject_id: ctx.subjectId, path_id: ctx.pathId }) : { units: [] };
  const banner = state.legacy && !state.enabled ? [optInBanner(ctx, () => listView(main, ctx))] : [];
  main.replaceChildren(element("div", "page-head", element("div", "", element("h1", "", TITLE))), element("div", "stack input-view", ...banner, dueList(due.units)));
}

export async function render(main, { unit_id: unitId }) {
  const active = await activeContext();
  if (!active.subject_id) {
    renderEmptySection(main, "recall", TITLE);
    return;
  }
  const ctx = { subjectId: active.subject_id, pathId: active.path_id };
  if (unitId) {
    unitView(main, ctx, unitId);
    return;
  }
  await listView(main, ctx);
}
