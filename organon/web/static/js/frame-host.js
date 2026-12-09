const SANDBOX = "allow-scripts";
const READY_TIMEOUT_MS = 3000;
const STATE_TIMEOUT_MS = 3000;
const RUN_GRACE_MS = 2000;
const LOAD_TIMEOUT_MS = 60000;
const DEFAULT_RUN_TIME_MS = 3000;
const MIN_HEIGHT_PX = 48;
const MAX_HEIGHT_PX = 4000;
const DEFAULT_TITLE = "Plugin";
const DEFAULT_LOCALE = "en";
const DEFAULT_THEME = "light";
const ENVELOPE_FIELDS = ["type", "contract", "id"];
const MESSAGE_FIELDS = {
  init: ["locale", "theme"],
  ready: [],
  loading: [],
  resize: ["height"],
  get_state: [],
  state: ["value"],
  submit: ["value"],
  activity: [],
  show_feedback: ["score", "feedback"],
  error: ["code", "message"],
  run: ["files", "entry", "tests", "limits"],
  result: ["tests", "stdout", "stderr", "timed_out", "memory_exceeded"],
};
const EVENT_TYPES = ["submit", "activity", "resize", "error"];

export class FrameTimeout extends Error {
  constructor(message) {
    super(message);
    this.name = "FrameTimeout";
    this.code = "frame_timeout";
  }
}

export class FrameRemoved extends Error {
  constructor() {
    super("the frame was removed");
    this.name = "FrameRemoved";
    this.code = "frame_removed";
  }
}

export function isValidMessage(data) {
  if (data === null || typeof data !== "object" || !Object.hasOwn(MESSAGE_FIELDS, data.type)) {
    return false;
  }
  const keys = [...ENVELOPE_FIELDS, ...MESSAGE_FIELDS[data.type]];
  return keys.every((key) => Object.hasOwn(data, key)) && typeof data.contract === "string" && typeof data.id === "string" && data.id.length > 0;
}

export function clampHeight(height) {
  return Math.min(MAX_HEIGHT_PX, Math.max(MIN_HEIGHT_PX, Math.ceil(Number(height) || 0)));
}

function createFrame(src, title) {
  const frame = document.createElement("iframe");
  frame.setAttribute("sandbox", SANDBOX);
  frame.setAttribute("referrerpolicy", "no-referrer");
  frame.setAttribute("loading", "eager");
  frame.setAttribute("title", title);
  Object.assign(frame.style, { display: "block", width: "100%", height: `${MIN_HEIGHT_PX}px`, border: "0" });
  frame.src = src;
  return frame;
}

function runTimeout(message) {
  return (message?.limits?.time_ms ?? DEFAULT_RUN_TIME_MS) + RUN_GRACE_MS;
}

export async function mountFrame(container, { src, contract, init = {}, title = DEFAULT_TITLE, timeoutMs = READY_TIMEOUT_MS }) {
  const frame = createFrame(src, title);
  let listeners = Object.fromEntries(EVENT_TYPES.map((type) => [type, []]));
  let waiting = {};
  let counter = 0;

  const nextId = () => {
    counter += 1;
    return `host-${counter}`;
  };

  const send = (type, fields = {}) => {
    frame.contentWindow?.postMessage({ id: nextId(), ...fields, type, contract }, "*");
  };

  const emit = (type, value) => listeners[type].forEach((fn) => fn(value));

  const listen = (type) => (fn) => {
    listeners = { ...listeners, [type]: [...listeners[type], fn] };
  };

  const removeWaiter = (type, entry) => {
    waiting = { ...waiting, [type]: (waiting[type] ?? []).filter((item) => item !== entry) };
  };

  const startTimer = (type, entry, ms) =>
    setTimeout(() => {
      removeWaiter(type, entry);
      entry.reject(new FrameTimeout(`no ${type} message within ${ms} ms`));
    }, ms);

  const waitFor = (type, ms) =>
    new Promise((resolve, reject) => {
      const entry = { resolve, reject, timer: 0, ms, extended: false };
      entry.timer = startTimer(type, entry, ms);
      waiting = { ...waiting, [type]: [...(waiting[type] ?? []), entry] };
    });

  const extendWaits = (type, extraMs) => {
    (waiting[type] ?? []).filter((entry) => !entry.extended).forEach((entry) => {
      clearTimeout(entry.timer);
      entry.extended = true;
      entry.timer = startTimer(type, entry, entry.ms + extraMs);
    });
  };

  const settle = (type, value) => {
    const [first] = waiting[type] ?? [];
    if (!first) {
      return;
    }
    clearTimeout(first.timer);
    removeWaiter(type, first);
    first.resolve(value);
  };

  const dispatch = {
    ready: () => settle("ready", null),
    loading: () => extendWaits("result", LOAD_TIMEOUT_MS),
    state: (message) => settle("state", message.value),
    result: (message) => settle("result", message),
    resize: (message) => {
      const height = clampHeight(message.height);
      frame.style.height = `${height}px`;
      emit("resize", { height, content_height: message.height });
    },
    submit: (message) => emit("submit", message.value),
    activity: (message) => emit("activity", { action: message.action ?? "" }),
    error: (message) => emit("error", { code: message.code, message: message.message }),
  };

  const onMessage = (event) => {
    if (event.source !== frame.contentWindow || !isValidMessage(event.data) || event.data.contract !== contract) {
      return;
    }
    dispatch[event.data.type]?.(event.data);
  };

  const destroy = () => {
    window.removeEventListener("message", onMessage);
    Object.values(waiting).flat().forEach((entry) => {
      clearTimeout(entry.timer);
      entry.reject(new FrameRemoved());
    });
    waiting = {};
    listeners = Object.fromEntries(EVENT_TYPES.map((type) => [type, []]));
    frame.remove();
  };

  window.addEventListener("message", onMessage);
  const ready = waitFor("ready", timeoutMs);
  container.append(frame);
  try {
    await ready;
  } catch (error) {
    destroy();
    throw error;
  }
  send("init", { locale: DEFAULT_LOCALE, theme: DEFAULT_THEME, ...init });

  return {
    getState() {
      const reply = waitFor("state", STATE_TIMEOUT_MS);
      send("get_state");
      return reply;
    },
    showFeedback(feedback) {
      send("show_feedback", feedback);
    },
    run(message) {
      const reply = waitFor("result", runTimeout(message));
      send("run", message);
      return reply;
    },
    onSubmit: listen("submit"),
    onActivity: listen("activity"),
    onResize: listen("resize"),
    onError: listen("error"),
    destroy,
  };
}
