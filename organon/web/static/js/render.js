import { mountFrame } from "./frame-host.js";

export const FENCE_PLACEHOLDER_ATTR = "data-fence-lang";

const ALLOWED_SCHEMES = ["http", "https", "mailto"];
const URL_SCHEME = /^([a-z][a-z0-9+.-]*):/i;
const EXTERNAL_HREF = /^(https?:|\/\/)/i;
const EXTERNAL_ATTRIBUTES = { target: "_blank", rel: "noopener noreferrer" };
const MATH_DELIMITERS = [
  { left: "$$", right: "$$", display: true },
  { left: "$", right: "$", display: false },
];
const MATH_FENCE = "$$";
const CODE_INDENT = 4;
const PLACEHOLDER_CLASS = "fence-placeholder";
const MATH_CLASS = "math";
const MATH_LANGUAGE = "math";
const RENDERER_CLASS = "renderer-block";
const RENDERER_CONTRACT = "renderer@1";
const RENDERER_STATE = { loading: "loading", ready: "ready", error: "error" };
const RENDER_TIMEOUT_MS = 3000;
const DARK_SCHEME = "(prefers-color-scheme: dark)";
const WHITESPACE = /\s/;
const DIGIT = /\d/;
const LINK_TARGET = /\]\((https?:|mailto:|#|\/)/;
const WIDE_BLOCK_CLASS = "wide-block";
const VENDOR_SCRIPTS = {
  markdown: { src: "/vendor/markdown-it/markdown-it.min.js", global: "markdownit" },
  highlight: {
    src: "/vendor/highlight/highlight.min.js",
    global: "hljs",
    styles: [
      { href: "/vendor/highlight/styles/github.min.css", media: "all" },
      { href: "/vendor/highlight/styles/github-dark.min.css", media: "(prefers-color-scheme: dark)" },
    ],
  },
  katex: { src: "/vendor/katex/katex.min.js", global: "katex", styles: [{ href: "/vendor/katex/katex.min.css", media: "all" }] },
  autoRender: { src: "/vendor/katex/contrib/auto-render.min.js", global: "renderMathInElement" },
};
const PARSER_SCRIPTS = ["markdown"];
const FENCE_SCRIPTS = ["markdown", "highlight"];
const MATH_SCRIPTS = ["katex", "autoRender"];
const FENCE_MARK = /`{3,}|~{3,}/;
const WIDE_KINDS = [
  { selector: "table", label: "Table" },
  { selector: "pre", label: "Code" },
  { selector: ".katex-display", label: "Formula" },
  { selector: `[${FENCE_PLACEHOLDER_ATTR}]`, label: "Code" },
];

function isAllowedLink(url) {
  const scheme = URL_SCHEME.exec(url.trim());
  return !scheme || ALLOWED_SCHEMES.includes(scheme[1].toLowerCase());
}

function closesMath(source, index, delimiter) {
  if (delimiter === MATH_FENCE) {
    return true;
  }
  return !WHITESPACE.test(source[index - 1]) && !DIGIT.test(source.charAt(index + 1));
}

function findMathEnd(source, start, delimiter) {
  const opensOnSpace = delimiter !== MATH_FENCE && WHITESPACE.test(source.charAt(start + 1));
  let depth = 0;
  for (let index = start + delimiter.length; !opensOnSpace && index < source.length; index += 1) {
    if (source[index] === "\\") {
      index += 1;
    } else if (source[index] === "`") {
      return -1;
    } else if (source[index] === "{") {
      depth += 1;
    } else if (source[index] === "}") {
      depth -= 1;
    } else if (depth <= 0 && source.startsWith(delimiter, index)) {
      return closesMath(source, index, delimiter) ? index + delimiter.length : -1;
    }
  }
  return -1;
}

function keepMathSource(state, silent) {
  if (state.src[state.pos] !== "$") {
    return false;
  }
  const delimiter = state.src.startsWith(MATH_FENCE, state.pos) ? MATH_FENCE : "$";
  const end = findMathEnd(state.src.slice(0, state.posMax), state.pos, delimiter);
  const source = state.src.slice(state.pos, end);
  if (end < 0 || LINK_TARGET.test(source)) {
    return false;
  }
  if (!silent) {
    state.push("math_open", "span", 1).attrSet("class", MATH_CLASS);
    state.push("text", "", 0).content = source;
    state.push("math_close", "span", -1);
  }
  state.pos = end;
  return true;
}

function lineText(state, line) {
  return state.src.slice(state.bMarks[line] + state.tShift[line], state.eMarks[line]).trimEnd();
}

function findMathBlockEnd(state, startLine, endLine) {
  for (let line = startLine + 1; line < endLine && state.sCount[line] >= state.blkIndent; line += 1) {
    if (lineText(state, line).endsWith(MATH_FENCE)) {
      return line + 1;
    }
  }
  return -1;
}

function keepMathBlock(state, startLine, endLine, silent) {
  const indented = state.sCount[startLine] - state.blkIndent >= CODE_INDENT;
  if (indented || lineText(state, startLine) !== MATH_FENCE) {
    return false;
  }
  const nextLine = findMathBlockEnd(state, startLine, endLine);
  if (nextLine < 0) {
    return false;
  }
  if (!silent) {
    state.push("paragraph_open", "p", 1);
    const inline = state.push("inline", "", 0);
    inline.content = state.getLines(startLine, nextLine, state.blkIndent, false).trim();
    inline.children = [];
    state.push("paragraph_close", "p", -1);
    state.line = nextLine;
  }
  return true;
}

function renderRendererBlock(escapeHtml, language, source, { plugin_id }) {
  const name = escapeHtml(language);
  const attributes = `data-renderer="${escapeHtml(plugin_id)}" data-language="${name}" data-testid="renderer-${name}"`;
  const code = `<pre data-testid="code-${name}"><code class="language-${name}">${escapeHtml(source)}</code></pre>`;
  return `<div class="${RENDERER_CLASS}" ${attributes}>${code}</div>\n`;
}

function renderFence(md, token, { fenceRenderers, renderers }) {
  const { escapeHtml, unescapeAll } = md.utils;
  const language = unescapeAll(token.info).trim().split(/\s+/)[0];
  const name = escapeHtml(language);
  if (Object.hasOwn(fenceRenderers, language)) {
    return `<div class="${PLACEHOLDER_CLASS}" ${FENCE_PLACEHOLDER_ATTR}="${name}">${escapeHtml(token.content)}</div>\n`;
  }
  if (language && window.hljs.getLanguage(language)) {
    const highlighted = window.hljs.highlight(token.content, { language }).value;
    return `<pre><code class="hljs language-${name}">${highlighted}</code></pre>\n`;
  }
  const isOther = language && language !== MATH_LANGUAGE;
  if (isOther && Object.hasOwn(renderers, language)) {
    return renderRendererBlock(escapeHtml, language, token.content, renderers[language]);
  }
  const testId = isOther ? ` data-testid="code-${name}"` : "";
  const languageClass = language ? ` class="language-${name}"` : "";
  return `<pre${testId}><code${languageClass}>${escapeHtml(token.content)}</code></pre>\n`;
}

function renderLinkOpen(tokens, index, options, env, renderer) {
  const token = tokens[index];
  if (EXTERNAL_HREF.test(token.attrGet("href"))) {
    Object.entries(EXTERNAL_ATTRIBUTES).forEach(([name, value]) => token.attrSet(name, value));
  }
  return renderer.renderToken(tokens, index, options);
}

function isOwnServer(url) {
  return URL.canParse(url, location.href) && new URL(url, location.href).origin === location.origin;
}

function createImageRule(md) {
  const renderImage = md.renderer.rules.image;
  return (tokens, index, options, env, renderer) => {
    const source = tokens[index].attrGet("src");
    if (isOwnServer(source)) {
      return renderImage(tokens, index, options, env, renderer);
    }
    const label = renderer.renderInlineAsText(tokens[index].children, options, env) || source;
    const attributes = Object.entries(EXTERNAL_ATTRIBUTES).map(([name, value]) => `${name}="${value}"`);
    return `<a href="${md.utils.escapeHtml(source)}" ${attributes.join(" ")}>${md.utils.escapeHtml(label)}</a>`;
  };
}

function createParser(fences) {
  const md = window.markdownit({ html: false, linkify: false, typographer: false, breaks: false });
  md.validateLink = isAllowedLink;
  md.inline.ruler.before("escape", "math", keepMathSource);
  md.block.ruler.before("fence", "math_block", keepMathBlock, { alt: ["paragraph", "blockquote", "list"] });
  md.renderer.rules.fence = (tokens, index) => renderFence(md, tokens[index], fences);
  md.renderer.rules.link_open = renderLinkOpen;
  md.renderer.rules.image = createImageRule(md);
  return md;
}

function renderMath(container) {
  container.querySelectorAll(`.${MATH_CLASS}`).forEach((element) => {
    window.renderMathInElement(element, { delimiters: MATH_DELIMITERS, throwOnError: false });
  });
}

function wrapBlock(block) {
  const wrapper = document.createElement("div");
  wrapper.className = WIDE_BLOCK_CLASS;
  wrapper.setAttribute("role", "region");
  wrapper.tabIndex = 0;
  wrapper.setAttribute("aria-label", WIDE_KINDS.find((kind) => block.matches(kind.selector)).label);
  wrapper.dataset.testid = WIDE_BLOCK_CLASS;
  block.replaceWith(wrapper);
  wrapper.append(block);
}

export function wrapWideBlocks(container) {
  const selector = WIDE_KINDS.map((kind) => kind.selector).join(", ");
  const unwrapped = [...container.querySelectorAll(selector)].filter(
    (block) => !block.parentElement.classList.contains(WIDE_BLOCK_CLASS),
  );
  unwrapped.forEach(wrapBlock);
  return unwrapped.length;
}

function showRendererError(block, fallback, message) {
  const note = document.createElement("p");
  note.className = "renderer-error";
  note.dataset.testid = "renderer-error";
  note.textContent = `Renderer error: ${message}`;
  fallback.hidden = false;
  block.append(note);
  block.dataset.state = RENDERER_STATE.error;
}

async function mountRenderer(block, source, { view_url }) {
  const fallback = block.firstElementChild;
  const { language } = block.dataset;
  const theme = window.matchMedia(DARK_SCHEME).matches ? "dark" : "light";
  const init = { theme, block: { language, source } };
  block.dataset.state = RENDERER_STATE.loading;
  try {
    const options = { src: view_url, contract: RENDERER_CONTRACT, init, title: `${language} block` };
    const handle = await mountFrame(block, options);
    const settle = () => {
      block.dataset.state = RENDERER_STATE.ready;
    };
    const timer = setTimeout(settle, RENDER_TIMEOUT_MS);
    handle.onResize(() => {
      clearTimeout(timer);
      settle();
    });
    handle.onError(({ message }) => {
      clearTimeout(timer);
      handle.destroy();
      showRendererError(block, fallback, message);
    });
    fallback.hidden = true;
  } catch (error) {
    showRendererError(block, fallback, error.message);
  }
}

function mountWhenVisible(container, renderers) {
  const blocks = [...container.querySelectorAll(`.${RENDERER_CLASS}`)];
  const sources = new Map(blocks.map((block) => [block, block.querySelector("code").textContent]));
  const observer = new IntersectionObserver((entries) => {
    entries
      .filter((entry) => entry.isIntersecting)
      .forEach(({ target }) => {
        observer.unobserve(target);
        mountRenderer(target, sources.get(target), renderers[target.dataset.language]);
      });
  });
  blocks.forEach((block) => observer.observe(block));
}

let vendorLoads = {};

function appendLoading(node, url) {
  return new Promise((resolve, reject) => {
    node.addEventListener("load", resolve);
    node.addEventListener("error", () => reject(new Error(`${url} did not load`)));
    document.head.append(node);
  });
}

function loadStyle({ href, media }) {
  const link = document.createElement("link");
  link.rel = "stylesheet";
  link.href = href;
  link.media = media;
  return appendLoading(link, href);
}

function loadScript(name) {
  const { src, styles = [] } = VENDOR_SCRIPTS[name];
  if (!vendorLoads[name]) {
    const script = document.createElement("script");
    script.src = src;
    script.async = false;
    const loading = Promise.all([appendLoading(script, src), ...styles.map(loadStyle)]);
    vendorLoads = { ...vendorLoads, [name]: loading };
  }
  return vendorLoads[name];
}

function whenLoaded(names) {
  const missing = names.filter((name) => !window[VENDOR_SCRIPTS[name].global]);
  return missing.length === 0 ? null : Promise.all(missing.map(loadScript));
}

function afterLoad(loading, step) {
  return loading ? loading.then(step) : step();
}

function finishRender(container, renderers) {
  renderMath(container);
  wrapWideBlocks(container);
  mountWhenVisible(container, renderers);
}

export function renderMarkdown(container, markdown, { fenceRenderers = {}, renderers = {} } = {}) {
  container.classList.add("rich-text");
  const parserScripts = FENCE_MARK.test(markdown) ? FENCE_SCRIPTS : PARSER_SCRIPTS;
  const rendering = afterLoad(whenLoaded(parserScripts), () => {
    container.innerHTML = createParser({ fenceRenderers, renderers }).render(markdown);
    const mathScripts = container.querySelector(`.${MATH_CLASS}`) ? MATH_SCRIPTS : [];
    return afterLoad(whenLoaded(mathScripts), () => finishRender(container, renderers));
  });
  return Promise.resolve(rendering);
}
