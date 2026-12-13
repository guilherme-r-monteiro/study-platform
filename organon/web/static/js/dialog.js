import { button, element, tagged } from "./lib/dom.js";

const ACCEPTED = "accepted";
const REASON_REQUIRED = "Write a reason first.";

function openDialog(title, ...parts) {
  const dialog = element("dialog", "dialog stack-sm", element("h2", "", title), ...parts);
  dialog.setAttribute("aria-label", title);
  const closed = new Promise((resolve) => {
    dialog.addEventListener("close", () => {
      dialog.remove();
      resolve(dialog.returnValue === ACCEPTED);
    });
  });
  document.body.append(dialog);
  dialog.showModal();
  return { dialog, closed };
}

export function confirmDialog({ title, text, confirmLabel, cancelLabel }) {
  const holder = {};
  const confirm = button(confirmLabel, "btn btn-primary", "dialog-confirm", () => holder.dialog.close(ACCEPTED));
  const cancel = button(cancelLabel, "btn", "dialog-cancel", () => holder.dialog.close());
  const opened = openDialog(title, element("p", "", text), element("div", "row", confirm, cancel));
  holder.dialog = opened.dialog;
  return opened.closed;
}

export async function flagDialog({ title, reasonLabel, sendLabel, cancelLabel }) {
  const holder = {};
  const field = tagged(element("textarea", "textarea"), "flag-reason");
  field.setAttribute("aria-label", reasonLabel);
  const error = element("p", "notice notice-bad", REASON_REQUIRED);
  error.hidden = true;
  error.setAttribute("role", "alert");
  const send = button(sendLabel, "btn btn-primary", "flag-send", () => {
    const missing = field.value.trim() === "";
    error.hidden = !missing;
    field.setAttribute("aria-invalid", String(missing));
    if (!missing) {
      holder.dialog.close(ACCEPTED);
    }
  });
  const cancel = button(cancelLabel, "btn", "flag-cancel", () => holder.dialog.close());
  const opened = openDialog(title, field, error, element("div", "row", send, cancel));
  holder.dialog = opened.dialog;
  const sent = await opened.closed;
  return sent ? field.value.trim() : null;
}
