import { call } from "./api.js";

const PHONE_MAX_WIDTH = 600;

export function deviceKind() {
  const narrow = window.innerWidth < PHONE_MAX_WIDTH;
  const touch = window.matchMedia("(pointer: coarse)").matches;
  return narrow || touch ? "phone" : "computer";
}

export function activeContext() {
  return call("get_active", {});
}
