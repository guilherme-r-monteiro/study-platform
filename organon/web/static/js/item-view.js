import { call } from "./api.js";
import { attachRunBridge, mountFrame } from "./frame-host.js";
import { answerText } from "./lib/answer-text.js";
import { renderMarkdown } from "./render.js";
import { activeContext } from "./state.js";
import { renderMedia } from "./render-media.js";

const ITEM_CONTRACT = "item-type@1";
const CODE_EXERCISE_TYPE = "code-exercise@1";
const DEFAULT_CODE_LANGUAGE = "python";
const FRAME_TITLE = "Item";
const SOURCE_HASH = "#/source/";
const PERCENT = 100;
const MS_PER_SECOND = 1000;
const PASS_RATING = 3;
const DEFAULT_LOCALE = "en";
const DARK_SCHEME = "(prefers-color-scheme: dark)";
const RATINGS = [
  { value: 1, label: "Again", className: "btn r-again" },
  { value: 2, label: "Hard", className: "btn" },
  { value: 3, label: "Good", className: "btn" },
  { value: 4, label: "Easy", className: "btn r-easy" },
];
const SHOW_ANSWER = "Show answer";
const SOURCE_LABEL = "Source";
const NEXT_LABEL = "Next";
const REQUEUE_NOTE = "This item comes back later in this session.";
const RATING_QUESTION = "How well did you recall it?";
const LOAD_FAILED = "The item did not load.";
const SESSION_DONE = "Session done";
const SAVE_FAILED = "The answer was not saved. Try again.";
const CONFIDENCE_NEEDED = "Choose Sure or Not sure first.";
const PRETEST_CONTEXT = "pretest";
const PRETEST_NOTE = "Pretest answers do not change your schedule.";
const SUBMIT_LABEL = "Submit";
const VIEW_SELECTOR = ":scope > .item-view";
const MAX_IMAGE_BYTES = 4 * 1024 * 1024;
const DEFAULT_ACCEPTS = ["file"];
const AUDIO_ACCEPTS = ["audio"];
const LEVEL_LINE_BREAK = "\n";
const GRADER_FAILED = "The grader failed";

let preloads = new Map();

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

function button(label, className, testid, onClick) {
  const node = tagged(element("button", className, label), testid);
  node.type = "button";
  node.addEventListener("click", onClick);
  return node;
}

function rendered(className, testid, markdown) {
  const node = tagged(element("div", className), testid);
  renderMarkdown(node, markdown);
  return node;
}

function promptText(body) {
  return [body?.prompt, body?.front].find((text) => typeof text === "string" && text.trim() !== "") ?? "";
}

function readAsDataUrl(blob) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result);
    reader.onerror = () => reject(reader.error);
    reader.readAsDataURL(blob);
  });
}

function hasImage(body) {
  return typeof body?.image?.file === "string";
}

async function imageOf(image) {
  const { subject_id: subjectId } = await activeContext();
  const path = image.file.split("/").map(encodeURIComponent).join("/");
  const response = await fetch(`/media/${encodeURIComponent(subjectId)}/${path}`);
  if (!response.ok) {
    return image;
  }
  const blob = await response.blob();
  return blob.size > MAX_IMAGE_BYTES ? { ...image, too_large: true } : { ...image, data_url: await readAsDataUrl(blob) };
}

async function withImage(init) {
  try {
    return { ...init, body: { ...init.body, image: await imageOf(init.body.image) } };
  } catch {
    return init;
  }
}

function frameInit(sessionItem) {
  const theme = window.matchMedia(DARK_SCHEME).matches ? "dark" : "light";
  const init = { body: sessionItem.body, item_id: sessionItem.item_id, locale: document.documentElement.lang || DEFAULT_LOCALE, theme };
  return sessionItem.rubric ? { ...init, rubric: sessionItem.rubric } : init;
}

async function codeFrameInit(sessionItem) {
  const init = frameInit(sessionItem);
  const probe = element("div", "");
  await renderMarkdown(probe, init.body.prompt ?? "");
  return { ...init, body: { ...init.body, prompt_html: probe.innerHTML } };
}

async function mountCodeFrame(slot, sessionItem) {
  const init = await codeFrameInit(sessionItem);
  const mounting = mountFrame(slot, { src: sessionItem.view_url, contract: ITEM_CONTRACT, init, title: FRAME_TITLE });
  const frame = tagged(slot.querySelector("iframe"), "item-frame");
  const handle = await mounting;
  frame.dataset.ready = "true";
  return handle;
}

function mountItemFrame(slot, sessionItem) {
  if (sessionItem.type === CODE_EXERCISE_TYPE) {
    return mountCodeFrame(slot, sessionItem);
  }
  const mount = (init) => {
    const mounting = mountFrame(slot, { src: sessionItem.view_url, contract: ITEM_CONTRACT, init, title: FRAME_TITLE });
    tagged(slot.querySelector("iframe"), "item-frame");
    return mounting;
  };
  const mounting = hasImage(sessionItem.body) ? withImage(frameInit(sessionItem)).then(mount) : mount(frameInit(sessionItem));
  return mounting.then((handle) => {
    slot.querySelector("iframe").dataset.ready = "true";
    return handle;
  });
}

function prepare(container, sessionItem) {
  const view = element("article", "item-view");
  view.dataset.itemId = sessionItem.item_id;
  view.hidden = true;
  const slot = element("div", "item-frame-slot card");
  view.append(slot);
  container.append(view);
  const ready = mountItemFrame(slot, sessionItem);
  ready.catch(() => undefined);
  const entry = { view, slot, ready };
  preloads = new Map([...preloads, [view, entry]]);
  return entry;
}

function takePrepared(container, sessionItem) {
  const view = [...container.querySelectorAll(VIEW_SELECTOR)].find(
    (candidate) => candidate.hidden && candidate.dataset.itemId === sessionItem.item_id && preloads.has(candidate),
  );
  return view ? preloads.get(view) : null;
}

function forget(view) {
  preloads.get(view)?.ready.then((handle) => handle.destroy(), () => undefined);
  preloads = new Map([...preloads].filter(([key]) => key !== view));
  view.remove();
}

function clearShown(container, keep) {
  [...container.querySelectorAll(VIEW_SELECTOR)].filter((view) => view !== keep && !view.hidden).forEach(forget);
}

function dropStalePreloads(container, upcoming) {
  [...container.querySelectorAll(VIEW_SELECTOR)]
    .filter((view) => view.hidden && view.dataset.itemId !== upcoming?.item_id)
    .forEach(forget);
}

export function preloadItem(container, sessionItem) {
  const existing = [...container.querySelectorAll(VIEW_SELECTOR)].some(
    (view) => view.hidden && view.dataset.itemId === sessionItem.item_id,
  );
  if (!existing) {
    prepare(container, sessionItem);
  }
}

function header(sessionItem, progress) {
  const parts = [];
  if (progress) {
    parts.push(tagged(element("p", "chip num session-count", `${progress.position} of ${progress.total}`), "session-progress"));
  }
  const prompt = promptText(sessionItem.body);
  if (prompt) {
    parts.push(rendered("item-prompt prompt", "item-prompt", prompt));
  }
  if (sessionItem.media?.length) {
    parts.push(renderMedia(tagged(element("div", "item-media"), "item-media"), sessionItem.media));
  }
  return parts;
}

function sourceUrl(itemId) {
  return `${SOURCE_HASH}${encodeURIComponent(itemId)}`;
}

function sourceLink(itemId) {
  const link = tagged(element("a", "btn source-link", SOURCE_LABEL), "source-link");
  link.href = sourceUrl(itemId);
  return link;
}

function ratingName(rating) {
  return RATINGS.find((entry) => entry.value === rating)?.label ?? String(rating);
}

function hasAnswer(answer) {
  return answer !== null && typeof answer === "object" ? Object.keys(answer).length > 0 : answer !== undefined;
}

function feedbackPanel(sessionItem, result) {
  const passed = result.grade.rating >= PASS_RATING;
  const score = tagged(element("span", "num", `${Math.round(result.grade.score * PERCENT)}%`), "grade-score");
  const title = element("p", "feedback-title", `${ratingName(result.grade.rating)} · `, score);
  const parts = [title];
  if (hasAnswer(result.correct_answer)) {
    const correct = element("div", "feedback-part", element("p", "muted small", "Correct answer"));
    correct.append(rendered("feedback-answer", "correct-answer", answerText(result.correct_answer, sessionItem.body)));
    parts.push(correct);
  }
  if (result.grade.feedback) {
    parts.push(rendered("feedback-part", "grader-feedback", result.grade.feedback));
  }
  if (result.requeued) {
    parts.push(tagged(element("p", "requeue-note", REQUEUE_NOTE), "requeued"));
  }
  if (sessionItem.context === PRETEST_CONTEXT) {
    parts.push(tagged(element("p", "muted small", PRETEST_NOTE), "pretest-note"));
  }
  parts.push(element("div", "row", sourceLink(sessionItem.item_id)));
  const panel = tagged(element("section", `feedback ${passed ? "feedback-ok" : "feedback-bad"}`, ...parts), "feedback");
  panel.setAttribute("role", "status");
  return panel;
}

function gradeSelfBlock(result) {
  const lines = result.grade.feedback.split(LEVEL_LINE_BREAK).filter((line) => line.trim() !== "");
  const title = element("p", "feedback-title", "Self-grade: ", element("span", "num", `${Math.round(result.grade.score * PERCENT)}%`));
  return tagged(element("section", "card card-body stack-sm grade-block", title, element("ul", "list", ...lines.map((line) => element("li", "", line)))), "grade-self");
}

const FILE_MODULE_PATHS = ["./inputs/file-input.js", "./lib/file-media.js", "./inputs/audio-errors.js"];

async function loadFileModules() {
  const modules = await Promise.all(FILE_MODULE_PATHS.map((path) => import(path)));
  return Object.assign({}, ...modules);
}

function referenceBlock(reference, fileModules) {
  const parts = [element("h3", "label", "Reference")];
  if (reference?.markdown) {
    parts.push(rendered("reference-text", "reference-text", reference.markdown));
  }
  if (reference?.media) {
    parts.push(fileModules.referenceMediaNode(reference.media));
  }
  return tagged(element("section", "card card-body stack-sm", ...parts), "reference");
}

function uploadedBlock(files, fileModules) {
  return tagged(element("section", "card card-body stack-sm", element("h3", "label", "Your work"), ...files.map(fileModules.fileMediaNode)), "input-media");
}

function fileFeedback(sessionItem, result, files, fileModules) {
  const compare = element("div", "compare", referenceBlock(sessionItem.body?.reference, fileModules), uploadedBlock(files, fileModules));
  return element("div", "stack-sm", gradeSelfBlock(result), compare);
}

function audioFeedback(result, files, fileModules) {
  const holder = element("div", "stack-sm");
  fileModules.renderErrorTimeline(holder, { audioUrl: files[0].url, duration_s: null, errors: result.grade.audio.errors });
  return holder;
}

function errorNote(text) {
  const note = element("p", "notice notice-warn", text);
  note.setAttribute("role", "alert");
  return note;
}

function createRun(view, sessionItem, options) {
  const controls = element("div", "item-controls");
  view.append(controls);
  const startedAt = new Date();
  let handle = null;
  let submitted = false;
  let fileControls = null;
  let fileModules = null;

  const submit = async (content) => {
    if (submitted) {
      return;
    }
    const confidence = options.confidence?.value() ?? undefined;
    if (options.confidence && !confidence) {
      controls.append(errorNote(CONFIDENCE_NEEDED));
      return;
    }
    submitted = true;
    const seconds = Math.max(0, (Date.now() - startedAt.getTime()) / MS_PER_SECOND);
    const body = {
      subject_id: options.subjectId,
      session_id: options.sessionId,
      item_id: sessionItem.item_id,
      context: sessionItem.context,
      content,
      confidence,
      started_at: startedAt.toISOString(),
      seconds,
    };
    try {
      const result = await call("submit_input", body);
      showResult(result);
    } catch {
      submitted = false;
      controls.append(errorNote(SAVE_FAILED));
    }
  };

  const showUngraded = (result) => {
    controls.querySelectorAll("[data-testid=item-submit]").forEach((node) => {
      node.disabled = true;
    });
    fileControls?.lock();
    controls.append(tagged(errorNote(result.grade_error ?? GRADER_FAILED), "grade-error"));
  };

  const showResult = (result) => {
    if (!result.grade) {
      showUngraded(result);
      return;
    }
    controls.querySelectorAll("[data-testid^=rate-]").forEach((node) => {
      node.disabled = true;
      node.setAttribute("aria-pressed", String(node.dataset.rating === String(result.grade.rating)));
    });
    controls.querySelectorAll(".notice").forEach((node) => node.remove());
    controls.querySelectorAll("[data-testid^=confidence-], [data-testid=item-submit]").forEach((node) => {
      node.disabled = true;
    });
    handle?.showFeedback({
      score: result.grade.score,
      feedback: result.grade.feedback,
      correct_answer: result.correct_answer,
      source_link: { ...result.source_link, url: sourceUrl(sessionItem.item_id) },
    });
    controls.append(feedbackPanel(sessionItem, result));
    if (fileControls) {
      fileControls.lock();
      controls.append(result.grade.audio ? audioFeedback(result, fileControls.files(), fileModules) : fileFeedback(sessionItem, result, fileControls.files(), fileModules));
    }
    if (options.onDone) {
      controls.append(button(NEXT_LABEL, "btn btn-primary btn-lg btn-block", "next", () => options.onDone(result)));
    }
  };

  const ratingRow = () => {
    const row = element("div", "rating");
    row.setAttribute("role", "group");
    row.setAttribute("aria-label", RATING_QUESTION);
    row.append(
      ...RATINGS.map(({ value, label, className }) => {
        const node = button(label, className, `rate-${value}`, () => submit({ rating: value }));
        node.dataset.rating = String(value);
        return node;
      }),
    );
    return row;
  };

  const showAnswer = async (trigger) => {
    trigger.disabled = true;
    try {
      const { answer } = await call("get_answer", { subject_id: options.subjectId, session_id: options.sessionId, item_id: sessionItem.item_id });
      trigger.remove();
      const panel = element("section", "card card-body answer-panel");
      panel.append(rendered("answer-text", "answer", answerText(answer, sessionItem.body)));
      controls.append(panel, ratingRow());
      handle?.showFeedback({ score: null, feedback: "", correct_answer: answer, source_link: { url: sourceUrl(sessionItem.item_id) } });
    } catch {
      trigger.disabled = false;
      controls.append(errorNote(LOAD_FAILED));
    }
  };

  const gatedSubmit = () => {
    let pending = null;
    const send = button(SUBMIT_LABEL, "btn btn-primary btn-lg btn-block", "item-submit", () => submit(pending));
    const refresh = () => {
      send.disabled = pending === null || options.confidence.value() === null;
    };
    options.confidence.onChange(refresh);
    refresh();
    controls.append(send);
    return (content) => {
      pending = content;
      refresh();
    };
  };

  const startFileFlow = async () => {
    fileModules = await loadFileModules();
    const filesSlot = element("div", "file-controls-slot");
    view.insertBefore(filesSlot, controls);
    const fileIds = () => fileControls.files().map((file) => file.file_id);
    let hostSubmit = null;
    fileControls = fileModules.mountFileControls(filesSlot, {
      accepts: sessionItem.body?.accepts ?? (sessionItem.audio_grader ? AUDIO_ACCEPTS : DEFAULT_ACCEPTS),
      subjectId: options.subjectId,
      itemId: sessionItem.item_id,
      onReady: () => {
        handle.sendFilesReady(fileIds());
        if (hostSubmit) {
          hostSubmit.disabled = false;
        }
      },
    });
    if (sessionItem.host_submit) {
      hostSubmit = button(SUBMIT_LABEL, "btn btn-primary btn-lg btn-block", "item-submit", () => submit({ files: fileIds() }));
      hostSubmit.disabled = true;
      controls.append(hostSubmit);
    } else {
      handle.onSubmit((content) => submit({ ...content, files: fileIds() }));
    }
  };

  return {
    start(frameHandle) {
      handle = frameHandle;
      if (options.confidence) {
        controls.append(options.confidence.element);
      }
      if (sessionItem.accepts_files) {
        startFileFlow().catch(() => controls.append(errorNote(LOAD_FAILED)));
      } else if (sessionItem.self_rated) {
        const trigger = button(SHOW_ANSWER, "btn btn-primary btn-lg btn-block", "show-answer", () => showAnswer(trigger));
        controls.append(trigger);
      } else if (sessionItem.type === CODE_EXERCISE_TYPE) {
        attachRunBridge(handle, {
          itemId: sessionItem.item_id,
          subjectId: options.subjectId,
          sessionId: options.sessionId,
          language: sessionItem.body.language ?? DEFAULT_CODE_LANGUAGE,
          submitInput: submit,
        });
      } else {
        handle.onSubmit(options.confidence ? gatedSubmit() : (content) => submit(content));
      }
    },
    fail() {
      controls.append(errorNote(LOAD_FAILED));
    },
  };
}

export async function showItem(container, sessionItem, { subjectId, sessionId, onDone, progress, upcoming, confidence } = {}) {
  const entry = takePrepared(container, sessionItem) ?? prepare(container, sessionItem);
  entry.view.hidden = false;
  clearShown(container, entry.view);
  dropStalePreloads(container, upcoming);
  entry.view.prepend(...header(sessionItem, progress));
  const run = createRun(entry.view, sessionItem, { subjectId, sessionId, onDone, confidence });
  try {
    run.start(await entry.ready);
  } catch {
    run.fail();
  }
  if (upcoming && entry.view.isConnected) {
    preloadItem(container, upcoming);
  }
}

export function endSession(container) {
  [...container.querySelectorAll(VIEW_SELECTOR)].forEach(forget);
  const done = tagged(element("p", "", element("b", "", SESSION_DONE)), "session-done");
  container.replaceChildren(element("div", "card card-body session-end", done));
}

export function playSession(container, { subjectId, sessionId, items, pickNext }) {
  const step = (queue, position, total) => {
    const [current, upcoming] = queue;
    const onDone = (result) => {
      const next = pickNext(result, queue);
      if (next.length === 0) {
        endSession(container);
        return;
      }
      step(next, position + 1, total + (result.requeued ? 1 : 0));
    };
    showItem(container, current, { subjectId, sessionId, onDone, upcoming, progress: { position, total } });
  };
  if (items.length === 0) {
    endSession(container);
    return;
  }
  step(items, 1, items.length);
}
