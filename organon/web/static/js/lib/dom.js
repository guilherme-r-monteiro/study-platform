const DATE_END = 10;
const TIME_START = 11;
const TIME_END = 16;

export function element(tag, className, ...children) {
  const node = document.createElement(tag);
  node.className = className;
  node.append(...children);
  return node;
}

export function tagged(node, testid) {
  node.dataset.testid = testid;
  return node;
}

export function button(label, className, testid, onClick) {
  const node = tagged(element("button", className, label), testid);
  node.type = "button";
  node.addEventListener("click", onClick);
  return node;
}

export function notice(text, kind = "warn") {
  const node = element("p", `notice notice-${kind}`, text);
  node.setAttribute("role", "alert");
  return node;
}

export function formatDate(iso) {
  return iso.slice(0, DATE_END);
}

export function formatAt(iso) {
  return `${formatDate(iso)} ${iso.slice(TIME_START, TIME_END)}`;
}
