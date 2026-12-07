const API_PREFIX = "/api/v1/";
const OFFLINE_ERRORS = [{ code: "offline" }];
const RESULT_EVENT = "organon:api-result";

export class ApiError extends Error {
  constructor(status, errors) {
    super(`API error ${status}`);
    this.name = "ApiError";
    this.status = status;
    this.errors = errors;
  }
}

function announce(ok) {
  window.dispatchEvent(new CustomEvent(RESULT_EVENT, { detail: { ok } }));
}

async function readErrors(response) {
  try {
    const payload = await response.json();
    return Array.isArray(payload.errors) ? payload.errors : [{ code: "http_error" }];
  } catch {
    return [{ code: "http_error" }];
  }
}

async function send(op, body) {
  try {
    return await fetch(`${API_PREFIX}${op}`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(body),
    });
  } catch {
    announce(false);
    throw new ApiError(0, OFFLINE_ERRORS);
  }
}

export async function call(op, body) {
  const response = await send(op, body);
  announce(true);
  if (response.status !== 200) {
    throw new ApiError(response.status, await readErrors(response));
  }
  return response.json();
}

export function onApiResult(listener) {
  window.addEventListener(RESULT_EVENT, (event) => listener(event.detail.ok));
}
