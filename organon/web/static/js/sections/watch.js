import { call } from "../api.js";
import { renderEmptySection } from "../router.js";
import { activeContext } from "../state.js";

const SECTION = "watch";
const TITLE = "Watch";
const SPEEDS = [0.75, 1, 1.25, 1.5, 1.75, 2];
const DEFAULT_SPEED = 1;
const SPEED_KEY = "organon.speed";
const SKIP_S = 15;
const SAVE_EVERY_MS = 15000;
const END_TOLERANCE_S = 0.25;
const SECONDS_PER_MINUTE = 60;
const SAVE_URL = "/api/v1/save_media_position";
const CORPUS_HASH = "#/corpus";
const VIDEO = "video";
const SESSION_ACTIONS = ["play", "pause", "seekbackward", "seekforward"];
const LOAD_FAILED = "The recording did not load.";
const ERROR_MESSAGES = {
  unknown_unit: "This unit is not in the active subject.",
  not_media_unit: "This unit has no audio or video.",
};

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

function button(testid, className, label, text) {
  const node = tagged(element("button", className, text), testid);
  node.type = "button";
  node.disabled = true;
  node.setAttribute("aria-label", label);
  return node;
}

function storedSpeed() {
  const speed = Number(localStorage.getItem(SPEED_KEY));
  return SPEEDS.includes(speed) ? speed : DEFAULT_SPEED;
}

function applySpeed(media, speed) {
  media.defaultPlaybackRate = speed;
  media.playbackRate = speed;
}

function speedSelect() {
  const select = tagged(element("select", "select player-speed"), "watch-speed");
  select.setAttribute("aria-label", "Speed");
  select.append(...SPEEDS.map((speed) => new Option(`${speed}×`, String(speed))));
  select.value = String(storedSpeed());
  return select;
}

function mediaElement(type) {
  const media = tagged(element(type, `watch-${type}`), "watch-media");
  media.preload = "metadata";
  media.playsInline = true;
  media.setAttribute("playsinline", "");
  applySpeed(media, storedSpeed());
  return media;
}

function buildPage(main) {
  const parts = {
    heading: element("h1", "", TITLE),
    media: mediaElement("audio"),
    ended: tagged(element("p", "watch-ended", "End of unit"), "watch-ended"),
    title: element("b", ""),
    time: tagged(element("span", ""), "watch-time"),
    back: button("watch-back", "player-btn", `Back ${SKIP_S} seconds`, `−${SKIP_S}`),
    play: button("watch-play", "player-btn player-play", "Play", "▶"),
    forward: button("watch-forward", "player-btn", `Forward ${SKIP_S} seconds`, `+${SKIP_S}`),
    speed: speedSelect(),
    source: element("a", "btn watch-source", "Source"),
  };
  parts.ended.hidden = true;
  parts.ended.setAttribute("role", "status");
  parts.source.href = CORPUS_HASH;
  const label = element("div", "player-title", parts.title, parts.time);
  const row = element("div", "player-row", label, parts.back, parts.play, parts.forward, parts.speed);
  const player = element("section", "player player-inline", row);
  player.setAttribute("aria-label", "Playback");
  main.replaceChildren(
    element("div", "page-head", element("div", "", parts.heading)),
    element("div", "stack", parts.media, parts.ended, player, element("div", "", parts.source)),
  );
  return parts;
}

function clockText(seconds) {
  const whole = Math.max(0, Math.floor(seconds));
  const rest = String(whole % SECONDS_PER_MINUTE).padStart(2, "0");
  return `${Math.floor(whole / SECONDS_PER_MINUTE)}:${rest}`;
}

function initialPosition(span) {
  const last = span.last_position_s;
  const inSpan = last !== null && last >= span.start_s && last <= span.end_s;
  return inSpan ? last : span.start_s;
}

function loadMedia(parts, span) {
  if (span.media_type === VIDEO) {
    const video = mediaElement(VIDEO);
    parts.media.replaceWith(video);
    parts.media = video;
  }
  const { media } = parts;
  media.dataset.start = span.start_s;
  media.dataset.end = span.end_s;
  media.controls = media.tagName === "AUDIO";
  media.tabIndex = -1;
  media.src = `${span.media_url}#t=${span.start_s},${span.end_s}`;
  media.currentTime = initialPosition(span);
  media.addEventListener(
    "loadedmetadata",
    () => {
      media.currentTime = initialPosition(span);
      applySpeed(media, storedSpeed());
    },
    { once: true },
  );
}

function positionSaver(subjectId, span, media) {
  const body = () => ({ subject_id: subjectId, unit_id: span.unit_id, position_s: media.currentTime });
  const warn = (error) => console.warn("media position not saved", { unitId: span.unit_id, error });
  return {
    save() {
      if (!media.error) {
        call("save_media_position", body()).catch(warn);
      }
    },
    saveOnExit() {
      if (!media.error) {
        const options = { method: "POST", headers: { "content-type": "application/json" }, keepalive: true };
        fetch(SAVE_URL, { ...options, body: JSON.stringify(body()) }).catch(warn);
      }
    },
  };
}

function playerActions(span, media, saver) {
  const play = () => {
    if (media.currentTime >= span.end_s - END_TOLERANCE_S) {
      media.currentTime = span.start_s;
    }
    media.play().catch((error) => console.warn("playback did not start", { unitId: span.unit_id, error }));
  };
  const skip = (seconds) => {
    media.currentTime = Math.min(Math.max(media.currentTime + seconds, span.start_s), span.end_s);
    saver.save();
  };
  return {
    play,
    pause: () => media.pause(),
    seekbackward: () => skip(-SKIP_S),
    seekforward: () => skip(SKIP_S),
  };
}

function refresh(parts, span) {
  const { media } = parts;
  if (media.currentTime >= span.end_s && !media.paused) {
    media.pause();
    media.currentTime = span.end_s;
  }
  const atEnd = media.ended || media.currentTime >= span.end_s - END_TOLERANCE_S;
  parts.ended.hidden = !(media.paused && atEnd);
  const elapsed = clockText(media.currentTime - span.start_s);
  parts.time.textContent = `${elapsed} / ${clockText(span.end_s - span.start_s)}`;
  parts.play.textContent = media.paused ? "▶" : "❚❚";
  parts.play.setAttribute("aria-label", media.paused ? "Play" : "Pause");
}

function bindControls(parts, actions, saver) {
  parts.play.addEventListener("click", () => {
    if (parts.media.paused) {
      actions.play();
    } else {
      actions.pause();
    }
    saver.save();
  });
  parts.back.addEventListener("click", actions.seekbackward);
  parts.forward.addEventListener("click", actions.seekforward);
  parts.speed.addEventListener("change", saver.save);
  for (const control of [parts.back, parts.play, parts.forward]) {
    control.disabled = false;
  }
}

function bindMedia(parts, span, saver) {
  let timer = null;
  const stopTimer = () => clearInterval(timer);
  for (const name of ["timeupdate", "seeking", "play", "ended", "loadedmetadata"]) {
    parts.media.addEventListener(name, () => refresh(parts, span));
  }
  parts.media.addEventListener("play", () => {
    stopTimer();
    timer = setInterval(saver.save, SAVE_EVERY_MS);
  });
  parts.media.addEventListener("pause", () => {
    stopTimer();
    refresh(parts, span);
    saver.save();
  });
  return stopTimer;
}

function setSessionActions(actions) {
  for (const name of SESSION_ACTIONS) {
    navigator.mediaSession.setActionHandler(name, actions?.[name] ?? null);
  }
}

function startSession(span, actions) {
  if (!("mediaSession" in navigator)) {
    return () => {};
  }
  navigator.mediaSession.metadata = new MediaMetadata({ title: span.title, artist: span.source_title });
  setSessionActions(actions);
  return () => {
    navigator.mediaSession.metadata = null;
    setSessionActions(null);
  };
}

function startPlayer(parts, subjectId, span) {
  parts.heading.textContent = span.title;
  parts.title.textContent = span.title;
  parts.source.textContent = `Source: ${span.source_title}`;
  loadMedia(parts, span);
  const saver = positionSaver(subjectId, span, parts.media);
  const actions = playerActions(span, parts.media, saver);
  const stopTimer = bindMedia(parts, span, saver);
  bindControls(parts, actions, saver);
  const endSession = startSession(span, actions);
  window.addEventListener("pagehide", saver.saveOnExit);
  window.addEventListener(
    "hashchange",
    () => {
      parts.media.pause();
      stopTimer();
      endSession();
      window.removeEventListener("pagehide", saver.saveOnExit);
    },
    { once: true },
  );
  refresh(parts, span);
}

function showProblem(main, text) {
  renderEmptySection(main, SECTION, TITLE);
  main.querySelector(`[data-testid=empty-${SECTION}]`).append(element("p", "", text));
}

async function load(main, parts, unitId) {
  try {
    const { subject_id: subjectId } = await activeContext();
    if (!subjectId) {
      showProblem(main, ERROR_MESSAGES.unknown_unit);
      return;
    }
    const span = await call("get_media_span", { subject_id: subjectId, unit_id: unitId });
    if (main.isConnected) {
      startPlayer(parts, subjectId, span);
    }
  } catch (error) {
    console.warn("watch section did not load", { unitId, error });
    showProblem(main, ERROR_MESSAGES[error.errors?.[0]?.code] ?? LOAD_FAILED);
  }
}

export function render(main, { unit_id: unitId }) {
  if (!unitId) {
    renderEmptySection(main, SECTION, TITLE);
    return;
  }
  const parts = buildPage(main);
  parts.speed.addEventListener("change", () => {
    localStorage.setItem(SPEED_KEY, parts.speed.value);
    applySpeed(parts.media, storedSpeed());
  });
  load(main, parts, unitId);
}
