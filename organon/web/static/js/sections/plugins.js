import { call } from "../api.js";

const WAITING = "awaiting_confirmation";
const WARNING = "This plugin runs code on this computer. Confirm only a plugin that you asked for.";
const EMPTY_TEXT = "No plugin waits for a confirmation.";
const LOAD_FAILED = "The plugin list did not load.";
const WEB_ONLY_CODE = "confirmation_required_from_web";
const WEB_ONLY_TEXT = "Confirm this plugin in the web interface on the computer.";
const DECISION_FAILED = "The decision was not saved.";
const CHECK_FAILED_CODE = "plugin_check_failed";
const CHECK_FAILED_TEXT = "The plugin did not pass its checks and was removed.";
const WARNING_ICON =
  '<svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3 2 20h20z"/><path d="M12 10v4M12 17v.5"/></svg>';

function element(tag, className, ...children) {
  const node = document.createElement(tag);
  node.className = className;
  node.append(...children);
  return node;
}

function notice(tone, text) {
  const node = element("div", `notice notice-${tone}`);
  node.setAttribute("role", "status");
  node.innerHTML = WARNING_ICON;
  node.append(element("p", "", text));
  return node;
}

function stateLabel(plugin, state) {
  const label = element("span", "chip", state);
  label.dataset.testid = `plugin-state-${plugin.plugin_id}-${plugin.version}`;
  return label;
}

function showFailure(plugin, errors, actions, message) {
  const failed = errors.filter((entry) => entry.code === CHECK_FAILED_CODE);
  if (failed.length) {
    actions.replaceChildren(stateLabel(plugin, "rejected"));
    const details = failed.map((entry) => `${entry.field}: ${entry.message}`).join("; ");
    message.replaceChildren(notice("bad", `${CHECK_FAILED_TEXT} ${details}`));
    return;
  }
  const webOnly = errors.some((entry) => entry.code === WEB_ONLY_CODE);
  message.replaceChildren(notice("bad", webOnly ? WEB_ONLY_TEXT : DECISION_FAILED));
  actions.querySelectorAll("button").forEach((button) => (button.disabled = false));
}

function pluginId(plugin) {
  const line = element("p", "num", `Plugin id: ${plugin.plugin_id}`);
  line.dataset.testid = `plugin-id-${plugin.plugin_id}-${plugin.version}`;
  return line;
}

function serverParts(plugin) {
  const rows = plugin.server_parts.map((part) => element("li", "", element("div", "list-main", element("b", "", part))));
  return element("div", "stack-sm", element("h3", "", "Server parts"), element("ul", "list", ...rows));
}

function decisionButton(plugin, decision, label, className) {
  const button = element("button", `btn ${className}`, label);
  button.type = "button";
  button.dataset.testid = `${decision}-${plugin.plugin_id}-${plugin.version}`;
  button.value = decision;
  return button;
}

async function decide(plugin, decision, actions, message) {
  const buttons = actions.querySelectorAll("button");
  buttons.forEach((button) => (button.disabled = true));
  message.replaceChildren();
  try {
    const { state } = await call("confirm_plugin", { plugin_id: plugin.plugin_id, version: plugin.version, decision });
    actions.replaceChildren(stateLabel(plugin, state));
  } catch (error) {
    showFailure(plugin, error.errors ?? [], actions, message);
  }
}

function card(plugin) {
  const actions = element(
    "div",
    "row",
    decisionButton(plugin, "confirm", "Confirm", "btn-primary"),
    decisionButton(plugin, "reject", "Reject", "btn-danger"),
  );
  const message = element("div", "");
  actions.addEventListener("click", (event) => {
    const button = event.target.closest("button");
    if (button) {
      decide(plugin, button.value, actions, message);
    }
  });
  const head = element(
    "div",
    "card-head",
    element("h2", "", plugin.title),
    element("span", "chip num", `v${plugin.version}`),
    element("span", "chip", plugin.kind),
    element("span", "chip", plugin.license),
  );
  const body = element(
    "div",
    "card-body stack",
    pluginId(plugin),
    notice("warn", WARNING),
    serverParts(plugin),
    element("p", "num", `Checks passed: ${plugin.passed_checks}`),
    actions,
    message,
  );
  const node = element("article", "card", head, body);
  node.dataset.testid = `plugin-card-${plugin.plugin_id}-${plugin.version}`;
  return node;
}

function emptyNotice() {
  const node = element("div", "card card-body", element("p", "", EMPTY_TEXT));
  node.dataset.testid = "plugin-confirmations-empty";
  return node;
}

async function fill(section) {
  try {
    const { plugins } = await call("list_plugins", {});
    const waiting = plugins.filter((plugin) => plugin.state === WAITING);
    section.replaceChildren(...(waiting.length ? waiting.map(card) : [emptyNotice()]));
  } catch {
    section.replaceChildren(notice("bad", LOAD_FAILED));
  }
}

export function render(main) {
  main.classList.add("fam-setup");
  const section = element("section", "stack");
  section.dataset.testid = "plugin-confirmations";
  section.setAttribute("aria-label", "Plugin confirmations");
  main.replaceChildren(element("div", "page-head", element("div", "", element("h1", "", "Plugins"))), section);
  fill(section);
}
