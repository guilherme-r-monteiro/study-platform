import { call } from "./api.js";

const BEAT_INTERVAL_MS = 30000;
const VISIBLE = "visible";
const POINTER_EVENTS = [["pointerdown", "input"], ["keydown", "input"], ["input", "input"], ["scroll", "scroll"]];
const PLAYBACK = "playback";
const FRAME = "frame";

let lastAct = null;

export function noteActivity(kind = FRAME) {
  lastAct = { at: Date.now(), kind };
}

function playing() {
  return [...document.querySelectorAll("audio, video")].some((media) => !media.paused && !media.ended);
}

function kindToSend() {
  if (document.visibilityState !== VISIBLE) {
    return null;
  }
  if (lastAct && Date.now() - lastAct.at <= BEAT_INTERVAL_MS) {
    return lastAct.kind;
  }
  return playing() ? PLAYBACK : null;
}

function countBeat() {
  document.body.dataset.beats = String(Number(document.body.dataset.beats) + 1);
}

function beat({ subjectId, getSessionId }) {
  const kind = kindToSend();
  if (kind === null) {
    return;
  }
  countBeat();
  call("post_activity", { subject_id: subjectId, session_id: getSessionId(), kind }).catch(() => undefined);
}

export function startHeartbeat({ subjectId, getSessionId = () => null }) {
  document.body.dataset.beats = "0";
  POINTER_EVENTS.forEach(([type, kind]) => {
    window.addEventListener(type, () => noteActivity(kind), { capture: true, passive: true });
  });
  return setInterval(() => beat({ subjectId, getSessionId }), BEAT_INTERVAL_MS);
}
