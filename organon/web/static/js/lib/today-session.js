import { call } from "../api.js";
import { activeContext, deviceKind } from "../state.js";

const TODAY_HASHES = ["", "#", "#/", "#/today"];

let early = null;

async function loadSession() {
  const active = await activeContext();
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
