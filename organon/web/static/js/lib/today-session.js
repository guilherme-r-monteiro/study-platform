import { call, readCall } from "../api.js";
import { activeContext, deviceKind } from "../state.js";

const TODAY_HASHES = ["", "#", "#/", "#/today"];

const EARLY_ACTIVE = "organonEarlyActive";

let early = null;

function activeAtStart() {
  const sending = window[EARLY_ACTIVE];
  window[EARLY_ACTIVE] = null;
  return sending ? readCall(sending) : activeContext();
}

async function loadSession() {
  const active = await activeAtStart();
  if (!active.subject_id || !active.path_id) {
    return { subjectId: null, session: null };
  }
  const session = await call("get_today", { subject_id: active.subject_id, device: deviceKind() });
  return { subjectId: active.subject_id, session };
}

export function startTodaySession() {
  if (TODAY_HASHES.includes(location.hash)) {
    early = loadSession();
    early.catch(() => undefined);
  }
}

export function todaySession() {
  const pending = early ?? loadSession();
  early = null;
  return pending;
}
