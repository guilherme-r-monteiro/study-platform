import { onApiResult } from "./api.js";

const BANNER_TEXT = "No connection to the computer. Your answers are not saved until the connection comes back.";
const ALERT_ICON =
  '<svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3 2 20h20z"/><path d="M12 10v4M12 17h.01"/></svg>';

function createBanner() {
  const banner = document.createElement("div");
  banner.className = "notice notice-warn offline-banner";
  banner.setAttribute("role", "status");
  banner.dataset.testid = "offline-banner";
  banner.hidden = true;
  banner.innerHTML = ALERT_ICON;
  const text = document.createElement("p");
  text.textContent = BANNER_TEXT;
  banner.append(text);
  return banner;
}

export function startOfflineBanner() {
  const banner = createBanner();
  const slot = document.getElementById("offline-slot");
  slot.replaceChildren(banner);
  const show = (visible) => {
    banner.hidden = !visible;
  };
  window.addEventListener("offline", () => show(true));
  window.addEventListener("online", () => show(false));
  onApiResult((ok) => show(!ok));
  show(navigator.onLine === false);
}
