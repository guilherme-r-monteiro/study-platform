import { activity, onGetState, onInit, ready, resize, submit } from "./frame-client.js";
import { LED_FORWARD_VOLTS, LED_LIT_AMPERES, partValue, solve } from "./solver.js";

const CONTRACT = "tool@1";
const SVG_NS = "http://www.w3.org/2000/svg";
const BOARD_WIDTH_PX = 900;
const BOARD_MIN_HEIGHT_PX = 340;
const SLOT_COLUMNS = 4;
const SLOT_LEFT_PX = 40;
const SLOT_TOP_PX = 40;
const SLOT_WIDTH_PX = 200;
const SLOT_HEIGHT_PX = 150;
const PART_HEIGHT_PX = 96;
const PIN_CENTER = { a: { x: 24, y: 68 }, b: { x: 136, y: 68 } };
const ID_PREFIX = { battery: "b", resistor: "r", led: "d", switch: "s" };
const DEFAULT_VALUE = { resistor: "470 ohm", led: "red", switch: "closed" };
const VALUE_OPTIONS = {
  battery: ["1.5 V", "3 V", "4.5 V", "9 V", "12 V"],
  resistor: ["100 ohm", "220 ohm", "470 ohm", "1 kohm", "10 kohm"],
  led: Object.keys(LED_FORWARD_VOLTS),
  switch: ["open", "closed"],
};
const TYPE_NAME = { battery: "battery", resistor: "resistor", led: "LED", switch: "switch" };
const HINT_IDLE = "Tap two pins to draw a wire.";
const ANODE_MARK = { battery: "+", led: "A" };

const board = document.getElementById("board");
const boardBox = document.querySelector("[data-testid=board-box]");
const wiresLayer = document.getElementById("wires");
const hint = document.querySelector("[data-testid=cb-hint]");
const valueInput = document.getElementById("value");
const valueOptions = document.getElementById("value-options");
const selectedName = document.getElementById("selected-name");
const problem = document.querySelector("[data-testid=cb-problem]");
const probeRows = document.getElementById("probe-rows");

let state = { parts: [], wires: [] };
let selectedPart = "";
let pendingPin = "";

function computeProbes(nextState) {
  try {
    return { probes: solve(nextState), message: "" };
  } catch (error) {
    return { probes: {}, message: error.message };
  }
}

function slotPosition(index) {
  return {
    x: SLOT_LEFT_PX + SLOT_WIDTH_PX * (index % SLOT_COLUMNS),
    y: SLOT_TOP_PX + SLOT_HEIGHT_PX * Math.floor(index / SLOT_COLUMNS),
  };
}

function nextPartId(type) {
  const used = new Set(state.parts.map((part) => part.id));
  let number = 1;
  while (used.has(`${ID_PREFIX[type]}${number}`)) {
    number += 1;
  }
  return `${ID_PREFIX[type]}${number}`;
}

function change(nextState, action) {
  const { probes } = computeProbes(nextState);
  state = { ...nextState, probes };
  render();
  activity(action);
}

function addPart(type) {
  const id = nextPartId(type);
  const part = { id, type, value: DEFAULT_VALUE[type], pins: [`${id}.a`, `${id}.b`], ...slotPosition(state.parts.length) };
  selectedPart = id;
  change({ ...state, parts: [...state.parts, part] }, "add-part");
}

function sameWire(wire, from, to) {
  return (wire.from === from && wire.to === to) || (wire.from === to && wire.to === from);
}

function tapPin(pin) {
  if (!pendingPin) {
    pendingPin = pin;
    hint.textContent = `Pin ${pin} chosen. Tap a second pin.`;
    render();
    return;
  }
  const from = pendingPin;
  pendingPin = "";
  hint.textContent = HINT_IDLE;
  if (from === pin || state.wires.some((wire) => sameWire(wire, from, pin))) {
    render();
    return;
  }
  change({ ...state, wires: [...state.wires, { from, to: pin }] }, "wire");
}

function selectPart(id) {
  selectedPart = id;
  problem.textContent = "";
  render();
}

function applyValue() {
  const part = state.parts.find((candidate) => candidate.id === selectedPart);
  if (!part || valueInput.value === part.value) {
    return;
  }
  const edited = { ...part, value: valueInput.value.trim() };
  try {
    partValue(edited);
  } catch (error) {
    problem.textContent = error.message;
    valueInput.value = part.value;
    return;
  }
  problem.textContent = "";
  change({ ...state, parts: state.parts.map((candidate) => (candidate.id === part.id ? edited : candidate)) }, "value");
}

function pinButton(part, pin, side) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = `pin pin-${side}`;
  button.dataset.testid = `pin-${pin}`;
  button.setAttribute("aria-label", `Pin ${pin}`);
  button.setAttribute("aria-pressed", String(pendingPin === pin));
  button.textContent = side === "a" ? (ANODE_MARK[part.type] ?? "") : "";
  button.addEventListener("click", () => tapPin(pin));
  return button;
}

function ledState(part, probes) {
  const amperes = probes[part.id]?.amperes ?? 0;
  const lit = amperes >= LED_LIT_AMPERES;
  const label = document.createElement("span");
  label.className = lit ? "led-state lit" : "led-state";
  label.dataset.testid = `led-${part.id}-state`;
  label.textContent = lit ? "lit" : "off";
  return label;
}

function partElement(part, probes) {
  const element = document.createElement("div");
  element.className = part.id === selectedPart ? "part selected" : "part";
  element.dataset.testid = `part-${part.id}`;
  element.style.left = `${part.x}px`;
  element.style.top = `${part.y}px`;
  const body = document.createElement("button");
  body.type = "button";
  body.className = "part-body";
  body.dataset.testid = `select-${part.id}`;
  body.textContent = `${part.id} ${TYPE_NAME[part.type]} ${part.value}`;
  body.addEventListener("click", () => selectPart(part.id));
  const children = [body, pinButton(part, part.pins[0], "a"), pinButton(part, part.pins[1], "b")];
  element.append(...(part.type === "led" ? [...children, ledState(part, probes)] : children));
  return element;
}

function pinPoint(pin) {
  const part = state.parts.find((candidate) => candidate.pins.includes(pin));
  if (!part) {
    return null;
  }
  const offset = PIN_CENTER[part.pins[0] === pin ? "a" : "b"];
  return { x: part.x + offset.x, y: part.y + offset.y };
}

function wireElement(wire) {
  const start = pinPoint(wire.from);
  const end = pinPoint(wire.to);
  if (!start || !end) {
    return null;
  }
  const line = document.createElementNS(SVG_NS, "line");
  [["x1", start.x], ["y1", start.y], ["x2", end.x], ["y2", end.y]].forEach(([name, value]) => line.setAttribute(name, String(value)));
  return line;
}

function formatted(value, scale, unit) {
  return `${(value * scale).toFixed(1)} ${unit}`;
}

function probeRow(part, probes) {
  const row = document.createElement("tr");
  const probe = probes[part.id] ?? { volts: 0, amperes: 0 };
  const cells = [part.id, formatted(probe.volts, 1, "V"), formatted(probe.amperes, 1000, "mA")].map((text, index) => {
    const cell = document.createElement(index === 0 ? "th" : "td");
    cell.textContent = text;
    return cell;
  });
  cells[0].setAttribute("scope", "row");
  row.dataset.testid = `probe-${part.id}`;
  row.append(...cells);
  return row;
}

function renderDetails() {
  const part = state.parts.find((candidate) => candidate.id === selectedPart);
  selectedName.textContent = part ? `${part.id} (${TYPE_NAME[part.type]})` : "no part";
  valueInput.disabled = !part;
  valueInput.value = part ? part.value : "";
  valueOptions.replaceChildren(
    ...(part ? VALUE_OPTIONS[part.type] : []).map((option) => Object.assign(document.createElement("option"), { value: option })),
  );
}

function boardHeight() {
  const lowest = Math.max(0, ...state.parts.map((part) => part.y + PART_HEIGHT_PX));
  return Math.max(BOARD_MIN_HEIGHT_PX, lowest + SLOT_TOP_PX);
}

function render() {
  const { probes, message } = computeProbes(state);
  board.style.height = `${boardHeight()}px`;
  wiresLayer.replaceChildren(...state.wires.map(wireElement).filter(Boolean));
  board.replaceChildren(wiresLayer, ...state.parts.map((part) => partElement(part, probes)));
  probeRows.replaceChildren(...state.parts.map((part) => probeRow(part, probes)));
  problem.textContent = message;
  renderDetails();
}

function reportSize() {
  resize(boardBox.scrollWidth > boardBox.clientWidth ? BOARD_WIDTH_PX : document.documentElement.scrollWidth);
}

onInit((message) => {
  document.documentElement.dataset.theme = message.theme === "dark" ? "dark" : "light";
  state = structuredClone(message.state ?? { parts: [], wires: [] });
  selectedPart = "";
  pendingPin = "";
  render();
  reportSize();
});
onGetState(() => structuredClone(state));

document.querySelectorAll("[data-type]").forEach((button) => button.addEventListener("click", () => addPart(button.dataset.type)));
valueInput.addEventListener("change", applyValue);
document.querySelector("[data-testid=cb-submit]").addEventListener("click", () => submit({ state: structuredClone(state) }));
window.addEventListener("resize", reportSize);

ready(CONTRACT);
