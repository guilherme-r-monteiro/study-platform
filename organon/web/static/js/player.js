const SKIP_SECONDS = 15;
const SAVE_EVERY_MS = 5000;
const ACTIVITY_EVERY_MS = 30000;
const SPEEDS = [0.75, 1, 1.25, 1.5, 1.75, 2];
const DEFAULT_SPEED = 1;
const POSITION_PREFIX = "organon.pos.";
const SPEED_KEY = "organon.listen.speed";
const SECONDS_PER_MINUTE = 60;
const SESSION_ACTIONS = ["play", "pause", "seekbackward", "seekforward"];

function element(tag, className, ...children) {
  const node = document.createElement(tag);
  node.className = className;
  node.append(...children);
  return node;
}

function control(testid, label, text) {
  const button = element("button", "player-btn", text);
  button.type = "button";
  button.dataset.testid = testid;
  button.setAttribute("aria-label", label);
  return button;
}

export function clock(totalSeconds) {
  const seconds = Math.max(0, Math.floor(Number(totalSeconds) || 0));
  return `${Math.floor(seconds / SECONDS_PER_MINUTE)}:${String(seconds % SECONDS_PER_MINUTE).padStart(2, "0")}`;
}

function speedSelect() {
  const select = element("select", "player-btn listen-speed");
  select.dataset.testid = "listen-speed";
  select.setAttribute("aria-label", "Speed");
  for (const speed of SPEEDS) {
    const option = element("option", "", `${speed}×`);
    option.value = String(speed);
    select.append(option);
  }
  return select;
}

function storedSpeed() {
  const speed = Number(localStorage.getItem(SPEED_KEY));
  return SPEEDS.includes(speed) ? speed : DEFAULT_SPEED;
}

function savedPosition(key) {
  const value = Number(localStorage.getItem(key));
  return Number.isFinite(value) && value > 0 ? value : 0;
}

function bindSession(audio, title, actions) {
  if (!("mediaSession" in navigator)) {
    return;
  }
  navigator.mediaSession.metadata = new MediaMetadata({ title, artist: "Organon" });
  for (const name of SESSION_ACTIONS) {
    navigator.mediaSession.setActionHandler(name, actions[name]);
  }
}

export function createPlayer(container, { src, positionKey, onActivity = () => {}, title = "", seconds = 0 }) {
  const storageKey = `${POSITION_PREFIX}${positionKey}`;
  const audio = element("audio", "");
  audio.preload = "metadata";
  audio.dataset.testid = "listen-audio";
  audio.src = src;
  const back = control("listen-back15", `Back ${SKIP_SECONDS} seconds`, `−${SKIP_SECONDS}`);
  const play = control("listen-play", "Play", "▶");
  play.classList.add("player-play");
  const forward = control("listen-fwd15", `Forward ${SKIP_SECONDS} seconds`, `+${SKIP_SECONDS}`);
  const speed = speedSelect();
  const seek = element("input", "listen-seek");
  seek.type = "range";
  seek.min = "0";
  seek.step = "1";
  seek.value = "0";
  seek.setAttribute("aria-label", "Position");
  const time = element("span", "listen-time");
  const row = element("div", "player-row", back, play, forward, speed);
  container.append(audio, seek, time, row);

  const length = () => (Number.isFinite(audio.duration) ? audio.duration : seconds);
  const save = () => localStorage.setItem(storageKey, String(audio.currentTime));
  const seekTo = (target) => {
    audio.currentTime = Math.min(Math.max(target, 0), length() || Infinity);
  };
  const paint = () => {
    seek.max = String(Math.floor(length()));
    seek.value = String(Math.floor(audio.currentTime));
    time.textContent = `${clock(audio.currentTime)} / ${clock(length())}`;
    play.textContent = audio.paused ? "▶" : "❚❚";
    play.setAttribute("aria-label", audio.paused ? "Play" : "Pause");
  };
  const actions = {
    play: () => audio.play().catch((error) => console.warn("playback did not start", { error })),
    pause: () => audio.pause(),
    seekbackward: () => seekTo(audio.currentTime - SKIP_SECONDS),
    seekforward: () => seekTo(audio.currentTime + SKIP_SECONDS),
  };

  speed.value = String(storedSpeed());
  audio.playbackRate = Number(speed.value);
  audio.currentTime = savedPosition(storageKey);
  speed.addEventListener("change", () => {
    audio.playbackRate = Number(speed.value);
    localStorage.setItem(SPEED_KEY, speed.value);
  });
  play.addEventListener("click", () => (audio.paused ? actions.play() : actions.pause()));
  back.addEventListener("click", actions.seekbackward);
  forward.addEventListener("click", actions.seekforward);
  seek.addEventListener("input", () => seekTo(Number(seek.value)));
  for (const name of ["timeupdate", "play", "pause", "loadedmetadata", "durationchange", "seeked"]) {
    audio.addEventListener(name, paint);
  }
  audio.addEventListener("pause", save);
  audio.addEventListener("ended", () => localStorage.removeItem(storageKey));
  let saveTimer = null;
  let activityTimer = null;
  audio.addEventListener("play", () => {
    clearInterval(saveTimer);
    clearInterval(activityTimer);
    saveTimer = setInterval(save, SAVE_EVERY_MS);
    activityTimer = setInterval(onActivity, ACTIVITY_EVERY_MS);
  });
  audio.addEventListener("pause", () => {
    clearInterval(saveTimer);
    clearInterval(activityTimer);
  });
  bindSession(audio, title, actions);
  window.addEventListener(
    "hashchange",
    () => {
      audio.pause();
      clearInterval(saveTimer);
      clearInterval(activityTimer);
    },
    { once: true },
  );
  paint();
  return audio;
}
