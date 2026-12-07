const DEFAULT_HASH = "#/today";
const CORPUS_HASH = "#/corpus";
const PARAM_PREFIX = ":";
const EMPTY_TITLE = "Nothing here yet";

function splitHash(hash) {
  const [path, query = ""] = hash.replace(/^#\/?/, "").split("?");
  return { parts: path.split("/"), query: Object.fromEntries(new URLSearchParams(query)) };
}

function matchPattern(pattern, parts) {
  const expected = pattern.split("/");
  if (expected.length !== parts.length) {
    return null;
  }
  const params = {};
  for (const [index, segment] of expected.entries()) {
    if (segment.startsWith(PARAM_PREFIX)) {
      params[segment.slice(PARAM_PREFIX.length)] = decodeURIComponent(parts[index]);
    } else if (segment !== parts[index]) {
      return null;
    }
  }
  return params;
}

function findRoute(routes, hash) {
  const { parts, query } = splitHash(hash);
  for (const route of routes) {
    const params = matchPattern(route.pattern, parts);
    if (params) {
      return { route, params: { ...params, query } };
    }
  }
  return null;
}

function addCorpusLink(main) {
  const link = document.createElement("a");
  link.className = "btn";
  link.href = CORPUS_HASH;
  link.textContent = "Open Corpus";
  const actions = document.createElement("div");
  actions.className = "empty-actions";
  actions.append(link);
  main.querySelector("[data-testid^=empty-]").append(actions);
}

function hasMissingParam(params) {
  return Object.entries(params).some(([key, value]) => key !== "query" && value === "");
}

function show(routes, onRoute) {
  const match = findRoute(routes, location.hash);
  if (!match) {
    location.replace(DEFAULT_HASH);
    return;
  }
  const main = document.createElement("main");
  main.className = "main";
  main.dataset.section = match.route.name;
  document.getElementById("view").replaceChildren(main);
  match.route.render(main, match.params);
  if (hasMissingParam(match.params)) {
    addCorpusLink(main);
  }
  onRoute(match.route.name);
  window.scrollTo(0, 0);
}

export function renderEmptySection(main, name, title) {
  const head = document.createElement("div");
  head.className = "page-head";
  const wrapper = document.createElement("div");
  const heading = document.createElement("h1");
  heading.textContent = title;
  wrapper.append(heading);
  head.append(wrapper);
  const empty = document.createElement("div");
  empty.className = "card card-body";
  empty.dataset.testid = `empty-${name}`;
  const message = document.createElement("p");
  const strong = document.createElement("b");
  strong.textContent = EMPTY_TITLE;
  message.append(strong);
  empty.append(message);
  main.replaceChildren(head, empty);
}

export function start(routes, onRoute) {
  const render = () => show(routes, onRoute);
  window.addEventListener("hashchange", render);
  render();
}
