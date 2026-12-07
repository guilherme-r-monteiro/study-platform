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
const MATH_IGNORED_TAGS = ["pre", "code", "script", "noscript", "style", "textarea"];
const PLACEHOLDER_CLASS = "fence-placeholder";
const LITERAL_DOLLAR_CLASS = "literal-dollar";
const WIDE_BLOCK_CLASS = "wide-block";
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

function findMathEnd(source, start, delimiter) {
  for (let index = start + delimiter.length; index < source.length; index += 1) {
    if (source[index] === "\\") {
      index += 1;
    } else if (source[index] === "`") {
      return -1;
    } else if (source.startsWith(delimiter, index)) {
      return index + delimiter.length;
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
  if (end < 0) {
    return false;
  }
  if (!silent) {
    state.push("text", "", 0).content = state.src.slice(state.pos, end);
  }
  state.pos = end;
  return true;
}

function keepLiteralDollar(state, silent) {
  if (!state.src.startsWith("\\$", state.pos)) {
    return false;
  }
  if (!silent) {
    state.push("literal_dollar", "", 0);
  }
  state.pos += 2;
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

function renderFence(md, token, fenceRenderers) {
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
  const languageClass = language ? ` class="language-${name}"` : "";
  return `<pre><code${languageClass}>${escapeHtml(token.content)}</code></pre>\n`;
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

function createParser(fenceRenderers) {
  const md = window.markdownit({ html: false, linkify: false, typographer: false, breaks: false });
  md.validateLink = isAllowedLink;
  md.inline.ruler.before("escape", "literal_dollar", keepLiteralDollar);
  md.inline.ruler.before("escape", "math", keepMathSource);
  md.block.ruler.before("fence", "math_block", keepMathBlock, { alt: ["paragraph", "blockquote", "list"] });
  md.renderer.rules.literal_dollar = () => `<span class="${LITERAL_DOLLAR_CLASS}">$</span>`;
  md.renderer.rules.fence = (tokens, index) => renderFence(md, tokens[index], fenceRenderers);
  md.renderer.rules.link_open = renderLinkOpen;
  md.renderer.rules.image = createImageRule(md);
  return md;
}

function renderMath(container) {
  window.renderMathInElement(container, {
    delimiters: MATH_DELIMITERS,
    ignoredTags: MATH_IGNORED_TAGS,
    ignoredClasses: [PLACEHOLDER_CLASS, LITERAL_DOLLAR_CLASS],
    throwOnError: false,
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

export function renderMarkdown(container, markdown, { fenceRenderers = {} } = {}) {
  container.classList.add("rich-text");
  container.innerHTML = createParser(fenceRenderers).render(markdown);
  renderMath(container);
  wrapWideBlocks(container);
}
