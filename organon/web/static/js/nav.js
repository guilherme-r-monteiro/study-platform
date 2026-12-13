const PHONE_MAX_WIDTH = 600;
const SECTION_TO_ITEM = {
  read: "today",
  item: "today",
  recall: "review",
  write: "review",
  watch: "listen",
  history: "progress",
  time: "plan",
  source: "corpus",
  plugins: "paths",
};

const ICONS = {
  today:
    '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>',
  review: '<rect x="6" y="3" width="14" height="16" rx="2"/><path d="M4 7v12a2 2 0 0 0 2 2h10"/>',
  listen: '<path d="M3 14v-2a9 9 0 0 1 18 0v2"/><rect x="3" y="14" width="5" height="7" rx="2"/><rect x="16" y="14" width="5" height="7" rx="2"/>',
  practice: '<path d="m8 8-5 4 5 4M16 8l5 4-5 4M14 4l-4 16"/>',
  progress: '<path d="M3 3v18h18"/><path d="m7 14 4-4 3 3 6-7"/>',
  plan: '<rect x="3" y="4" width="18" height="17" rx="2"/><path d="M3 9h18M8 2v4M16 2v4"/>',
  corpus: '<path d="M4 4h4v16H4zM10 4h4v16h-4z"/><path d="m16 5 3.8-1 3 15.4-3.8 1z"/>',
  paths: '<path d="M5 21V4M5 4h11l-2 4 2 4H5"/>',
  legacy: '<path d="M9 14 4 9l5-5"/><path d="M4 9h10a6 6 0 0 1 0 12h-3"/>',
  more: '<circle cx="5" cy="12" r="1.5"/><circle cx="12" cy="12" r="1.5"/><circle cx="19" cy="12" r="1.5"/>',
};

const ITEMS = {
  today: { label: "Today", family: "study" },
  review: { label: "Review", family: "study" },
  listen: { label: "Listen", family: "study" },
  practice: { label: "Practice", family: "practice" },
  progress: { label: "Progress", family: "progress" },
  plan: { label: "Plan", family: "progress" },
  corpus: { label: "Corpus", family: "setup" },
  paths: { label: "Paths", family: "setup" },
};

const SIDEBAR_GROUPS = [
  ["today", "review", "listen"],
  ["practice"],
  ["progress", "plan"],
  ["corpus", "paths"],
];
const PHONE_BAR = ["today", "review", "practice", "progress"];
const PHONE_SHEET = ["listen", "plan", "corpus", "paths"];
const LEGACY_HREF = "/legacy/";
const HEALTH_URL = "/api/v1/health";
const SHEET_ID = "more-sheet";
const TOPBAR_MENU = "[data-testid=topbar-menu]";

function icon(name) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("class", "icon");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("aria-hidden", "true");
  svg.innerHTML = ICONS[name];
  return svg;
}

function link(name, className) {
  const item = ITEMS[name];
  const anchor = document.createElement("a");
  anchor.href = `#/${name}`;
  anchor.dataset.nav = name;
  anchor.className = className;
  anchor.append(icon(name), item.label);
  return anchor;
}

function legacyLink(className) {
  const anchor = document.createElement("a");
  anchor.href = LEGACY_HREF;
  anchor.dataset.nav = "legacy";
  anchor.className = className;
  anchor.append(icon("legacy"), "Previous interface");
  return anchor;
}

function legacyRow(linkClass, rowClass) {
  const row = document.createElement("li");
  row.className = rowClass;
  row.append(legacyLink(linkClass));
  return row;
}

async function legacyIsOn() {
  try {
    const response = await fetch(HEALTH_URL);
    return (await response.json()).legacy === true;
  } catch {
    return false;
  }
}

function buildSidebar(withLegacy) {
  const brand = document.createElement("div");
  brand.className = "nav-brand";
  brand.innerHTML = '<span class="brand-mark" aria-hidden="true"></span>Organon';
  const groups = SIDEBAR_GROUPS.map((names) => {
    const list = document.createElement("ul");
    list.className = `nav-group fam-${ITEMS[names[0]].family}`;
    for (const name of names) {
      const row = document.createElement("li");
      row.append(link(name, "nav-link"));
      list.append(row);
    }
    return list;
  });
  if (withLegacy) {
    const list = document.createElement("ul");
    list.className = "nav-group fam-setup";
    list.append(legacyRow("nav-link", ""));
    groups.push(list);
  }
  return [brand, ...groups];
}

function buildMoreButton() {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "tabbar-more fam-setup";
  button.dataset.testid = "nav-more";
  button.setAttribute("aria-expanded", "false");
  button.setAttribute("aria-controls", SHEET_ID);
  button.append(icon("more"), "More");
  return button;
}

function buildTabs() {
  const tabs = PHONE_BAR.map((name) => link(name, `fam-${ITEMS[name].family}`));
  return [...tabs, buildMoreButton()];
}

function buildSheet(withLegacy) {
  const sheet = document.createElement("div");
  sheet.className = "sheet";
  sheet.id = SHEET_ID;
  sheet.setAttribute("role", "dialog");
  sheet.setAttribute("aria-label", "More sections");
  const list = document.createElement("ul");
  list.className = "nav-list";
  for (const name of PHONE_SHEET) {
    const row = document.createElement("li");
    row.className = `fam-${ITEMS[name].family}`;
    row.append(link(name, ""));
    list.append(row);
  }
  if (withLegacy) {
    list.append(legacyRow("", "fam-setup"));
  }
  sheet.append(list);
  return sheet;
}

function setCurrentAttribute(element, isCurrent) {
  if (isCurrent) {
    element.setAttribute("aria-current", "page");
  } else {
    element.removeAttribute("aria-current");
  }
}

export function startNav(nav) {
  const query = window.matchMedia(`(min-width: ${PHONE_MAX_WIDTH}px)`);
  let current = null;
  let withLegacy = false;

  const markCurrent = () => {
    const item = SECTION_TO_ITEM[current] ?? current;
    for (const anchor of nav.querySelectorAll("[data-nav]")) {
      setCurrentAttribute(anchor, anchor.dataset.nav === item);
    }
    const more = nav.querySelector("[data-testid=nav-more]");
    if (more) {
      setCurrentAttribute(more, PHONE_SHEET.includes(item));
    }
  };

  const closeSheet = () => {
    nav.querySelector(`#${SHEET_ID}`)?.remove();
    nav.querySelector("[data-testid=nav-more]")?.setAttribute("aria-expanded", "false");
  };

  const openSheet = () => {
    const sheet = buildSheet(withLegacy);
    sheet.addEventListener("click", () => setTimeout(closeSheet));
    nav.append(sheet);
    nav.querySelector("[data-testid=nav-more]").setAttribute("aria-expanded", "true");
    markCurrent();
  };

  const toggleSheet = () => {
    if (nav.querySelector(`#${SHEET_ID}`)) {
      closeSheet();
    } else {
      openSheet();
    }
  };

  const build = () => {
    if (query.matches) {
      nav.className = "sidebar";
      nav.replaceChildren(...buildSidebar(withLegacy));
    } else {
      nav.className = "tabbar";
      nav.replaceChildren(...buildTabs());
      nav.querySelector("[data-testid=nav-more]").addEventListener("click", toggleSheet);
    }
    markCurrent();
  };

  query.addEventListener("change", build);
  document.addEventListener("click", (event) => {
    if (!nav.contains(event.target) && !event.target.closest(TOPBAR_MENU)) {
      closeSheet();
    }
  });
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      closeSheet();
    }
  });
  document.querySelector(TOPBAR_MENU).addEventListener("click", () => {
    if (!query.matches) {
      toggleSheet();
    }
  });
  build();
  legacyIsOn().then((on) => {
    withLegacy = on;
    build();
  });

  return {
    setCurrent(name) {
      current = name;
      closeSheet();
      markCurrent();
    },
  };
}
