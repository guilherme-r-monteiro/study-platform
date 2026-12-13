import { element, tagged } from "../lib/dom.js";

const PERCENT = 100;
const RECORDING_LABEL = "Your recording";
const TIMELINE_LABEL = "Errors on the recording";
const NO_ERRORS_TEXT = "No errors found.";

function endOfErrors(errors) {
  return Math.max(0, ...errors.map((error) => error.end_s));
}

function spanPercent(error, durationS) {
  const start = Math.min(PERCENT, (error.start_s / durationS) * PERCENT);
  const length = Math.min(PERCENT - start, ((error.end_s - error.start_s) / durationS) * PERCENT);
  return { start, length };
}

function marker(error, audio, durationOf) {
  const node = element("button", "audio-error", error.label);
  node.type = "button";
  node.dataset.testid = "audio-error";
  node.dataset.start = String(error.start_s);
  node.dataset.end = String(error.end_s);
  node.setAttribute("aria-label", `${error.label}: ${error.message}`);
  node.title = error.message;
  node.addEventListener("click", () => {
    audio.currentTime = error.start_s;
    audio.play().catch(() => undefined);
  });
  const place = () => {
    const { start, length } = spanPercent(error, durationOf());
    node.style.setProperty("--start", String(start));
    node.style.setProperty("--length", String(length));
  };
  place();
  return { node, place };
}

export function renderErrorTimeline(container, { audioUrl, duration_s: durationS, errors }) {
  const audio = element("audio", "file-media file-media-audio");
  audio.controls = true;
  audio.preload = "metadata";
  audio.src = audioUrl;
  audio.setAttribute("aria-label", RECORDING_LABEL);
  const durationOf = () => {
    const known = Number.isFinite(audio.duration) && audio.duration > 0 ? audio.duration : durationS;
    return known > 0 ? known : Math.max(endOfErrors(errors), 1);
  };
  const markers = errors.map((error) => marker(error, audio, durationOf));
  const bar = element("div", "audio-timeline-bar", ...markers.map(({ node }) => node));
  bar.setAttribute("role", "group");
  bar.setAttribute("aria-label", TIMELINE_LABEL);
  const note = errors.length === 0 ? [element("p", "muted small", NO_ERRORS_TEXT)] : [];
  const timeline = tagged(element("section", "stack-sm audio-timeline", audio, bar, ...note), "audio-timeline");
  audio.addEventListener("loadedmetadata", () => markers.forEach(({ place }) => place()));
  audio.addEventListener("durationchange", () => markers.forEach(({ place }) => place()));
  container.append(timeline);
  return timeline;
}
