import { call } from "../api.js";
import { activeContext } from "../state.js";

const PLUGINS_HASH = "#/paths/plugins";
const DAYS = [
  ["mon", "Monday"],
  ["tue", "Tuesday"],
  ["wed", "Wednesday"],
  ["thu", "Thursday"],
  ["fri", "Friday"],
  ["sat", "Saturday"],
  ["sun", "Sunday"],
];
const MAX_MINUTES = 1440;
const ISO_DAY_LOCALE = "sv-SE";
const NO_PATHS = "No path yet. Ask the agent to make one.";
const LOAD_FAILED = "The paths did not load.";
const SAVED = "Saved";
const NOT_SAVED = "Not saved.";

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

function button(className, label, type = "button") {
  const node = element("button", className, label);
  node.type = type;
  return node;
}

function card(title, ...children) {
  return element("section", "card", element("div", "card-head", element("h2", "", title)), ...children);
}

function message(text) {
  return element("div", "card card-body", element("p", "", text));
}

function plural(count, noun) {
  return `${count} ${noun}${count === 1 ? "" : "s"}`;
}

function activeMark(view, path) {
  if (path.active) {
    return tagged(element("span", "chip chip-ok", "Active"), "path-active");
  }
  const make = tagged(button("btn", "Make active"), "make-active");
  make.addEventListener("click", () => makeActive(view, path.path_id, make));
  return make;
}

function pathCard(view, path) {
  const title = element("h2", "", button("path-select", path.title));
  const deadline = path.deadline ? `Deadline ${path.deadline}` : "No deadline";
  const meta = [plural(path.unit_count, "unit"), deadline, `Version ${path.version}`].join(" · ");
  const body = element(
    "div",
    "card-body stack-sm",
    tagged(element("p", "path-goal", path.goal), "path-goal"),
    element("p", "muted small num", meta),
  );
  const node = tagged(
    element("article", "card path-card", element("div", "card-head", title, activeMark(view, path)), body),
    "path-card",
  );
  node.dataset.pathId = path.path_id;
  node.addEventListener("click", () => select(view, path.path_id));
  return node;
}

function markSelected(view) {
  view.list.querySelectorAll("[data-path-id]").forEach((node) => {
    if (node.dataset.pathId === view.selectedId) {
      node.setAttribute("aria-current", "true");
    } else {
      node.removeAttribute("aria-current");
    }
  });
}

async function drawList(view) {
  const { paths } = await call("list_paths", { subject_id: view.subjectId });
  view.list.replaceChildren(...paths.map((path) => pathCard(view, path)));
  markSelected(view);
  return paths;
}

function unitRow(unit) {
  const row = element(
    "li",
    "",
    element("div", "list-main", element("b", "", unit.title)),
    element("span", "list-meta", `${unit.minutes} min`),
  );
  return tagged(row, "path-unit");
}

function input(type, name, testid, value) {
  const node = tagged(element("input", "input"), testid);
  node.type = type;
  node.name = name;
  node.id = testid;
  node.value = value;
  return node;
}

function field(label, control) {
  const name = element("label", "label", label);
  name.htmlFor = control.id;
  const error = tagged(element("p", "field-error small"), `${control.id}-error`);
  error.id = `${control.id}-error`;
  error.hidden = true;
  control.setAttribute("aria-describedby", error.id);
  return element("div", "field", name, control, error);
}

function minuteField([day, label], minutes) {
  const control = input("number", `time_target.minutes.${day}`, `minutes-${day}`, minutes);
  control.min = 0;
  control.max = MAX_MINUTES;
  control.required = true;
  control.inputMode = "numeric";
  return field(label, control);
}

function settingsFields(detail) {
  const validFrom = input("date", "time_target.valid_from", "valid-from", new Date().toLocaleDateString(ISO_DAY_LOCALE));
  validFrom.required = true;
  const minutes = DAYS.map((day) => minuteField(day, detail.time_target.minutes[day[0]]));
  const group = element("fieldset", "minutes", element("legend", "label", "Minutes per day"), ...minutes);
  return [
    field("Deadline", input("date", "deadline", "deadline", detail.deadline ?? "")),
    group,
    field("Valid from", validFrom),
    field("Voice", input("text", "voice.voice", "voice", detail.voice?.voice ?? "")),
    field("Voice language", input("text", "voice.language", "voice-language", detail.voice?.language ?? "")),
  ];
}

function readValue(form, name) {
  return form.elements.namedItem(name).value;
}

function readTimeTarget(form) {
  const minutes = DAYS.map(([day]) => [day, Number(readValue(form, `time_target.minutes.${day}`))]);
  return { valid_from: readValue(form, "time_target.valid_from"), minutes: Object.fromEntries(minutes) };
}

function settingsChange(form, baseline) {
  const change = { deadline: readValue(form, "deadline") || null };
  const timeTarget = readTimeTarget(form);
  if (JSON.stringify(timeTarget) !== baseline.timeTarget) {
    change.time_target = timeTarget;
  }
  const voice = { voice: readValue(form, "voice.voice"), language: readValue(form, "voice.language") };
  if (baseline.hasVoice || voice.voice || voice.language) {
    change.voice = voice;
  }
  return change;
}

function baselineOf(form) {
  return {
    timeTarget: JSON.stringify(readTimeTarget(form)),
    hasVoice: Boolean(readValue(form, "voice.voice") || readValue(form, "voice.language")),
  };
}

function clearErrors(form) {
  form.querySelectorAll(".field-error").forEach((node) => {
    node.hidden = true;
    node.textContent = "";
  });
  form.querySelectorAll("[aria-invalid]").forEach((node) => node.removeAttribute("aria-invalid"));
}

function showErrors(form, status, errors) {
  const unplaced = [];
  for (const error of errors) {
    const control = error.field && form.elements.namedItem(error.field);
    if (!control) {
      unplaced.push(error.message);
      continue;
    }
    const note = form.querySelector(`#${control.id}-error`);
    note.textContent = error.message;
    note.hidden = false;
    control.setAttribute("aria-invalid", "true");
  }
  status.textContent = [NOT_SAVED, ...unplaced].join(" ").trim();
}

async function save(view, pathId, { form, status, submit, baseline }) {
  clearErrors(form);
  status.textContent = "";
  submit.disabled = true;
  try {
    const change = settingsChange(form, baseline);
    await call("update_path_settings", { subject_id: view.subjectId, path_id: pathId, ...change });
  } catch (error) {
    showErrors(form, status, error.errors ?? []);
    return;
  } finally {
    submit.disabled = false;
  }
  Object.assign(baseline, baselineOf(form));
  status.textContent = SAVED;
  await drawList(view).catch(() => view.list.replaceChildren(message(LOAD_FAILED)));
}

function settingsForm(view, detail) {
  const submit = tagged(button("btn btn-primary", "Save", "submit"), "save-settings");
  const status = tagged(element("p", "settings-status"), "settings-status");
  status.setAttribute("role", "status");
  const form = element("form", "card-body stack path-settings", ...settingsFields(detail), submit, status);
  const parts = { form, status, submit, baseline: baselineOf(form) };
  form.addEventListener("input", () => (status.textContent = ""));
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    save(view, detail.path_id, parts);
  });
  return card(detail.title, form);
}

async function select(view, pathId) {
  if (view.selectedId === pathId) {
    return;
  }
  view.selectedId = pathId;
  markSelected(view);
  view.units.replaceChildren();
  view.settings.replaceChildren();
  try {
    const detail = await call("get_path", { subject_id: view.subjectId, path_id: pathId });
    if (view.selectedId !== pathId) {
      return;
    }
    view.units.replaceChildren(card("Units", element("ol", "list", ...detail.units.map(unitRow))));
    view.settings.replaceChildren(settingsForm(view, detail));
  } catch {
    view.selectedId = null;
    view.settings.replaceChildren(message(LOAD_FAILED));
  }
}

async function makeActive(view, pathId, control) {
  control.disabled = true;
  try {
    await call("set_active_path", { subject_id: view.subjectId, path_id: pathId });
    await drawList(view);
  } catch {
    control.disabled = false;
    view.settings.replaceChildren(message(LOAD_FAILED));
    view.selectedId = null;
  }
}

async function load(body) {
  try {
    const { subject_id: subjectId } = await activeContext();
    const view = {
      subjectId,
      selectedId: null,
      list: element("div", "stack"),
      units: element("div", ""),
      settings: element("aside", "stack"),
    };
    const paths = subjectId ? await drawList(view) : [];
    if (!paths.length) {
      body.replaceChildren(tagged(message(NO_PATHS), "empty-paths"));
      return;
    }
    body.replaceChildren(element("div", "layout", element("div", "stack", view.list, view.units), view.settings));
    await select(view, (paths.find((path) => path.active) ?? paths[0]).path_id);
  } catch {
    body.replaceChildren(message(LOAD_FAILED));
  }
}

export function render(main) {
  main.classList.add("fam-setup");
  const plugins = element("a", "btn", "Plugins");
  plugins.href = PLUGINS_HASH;
  const body = element("div", "");
  const head = element("div", "page-head", element("div", "", element("h1", "", "Paths")), plugins);
  main.replaceChildren(head, body);
  load(body);
}
