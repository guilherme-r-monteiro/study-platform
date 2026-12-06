# S07C: Render pipeline: Markdown, math, code, tables, wide blocks

Wave 3. Model class: low-budget implementer (vendored libraries and one module). Size: M. Slice: 7.

## 1. Goal

Give the web interface one module that renders the Markdown of units, items and answers: text, math with KaTeX, code with syntax highlight, tables, and fenced blocks. Raw HTML in the Markdown is shown as text, so an item cannot run a script in the page.
Each block that is wider than the screen scrolls sideways in its own box, and the page keeps the width of the screen.

- System requirements delivered: `SYS_STUDY_RichText` (Markdown, math, code, tables; a fenced block without a renderer shows as code; S15B adds renderer plugins), `SYS_STUDY_WideBlocks`.
- Acceptance scenarios moved forward: `VAL_STUDY_PhoneSession` (pages fit the phone).

## 2. Depends on

| Step | What it gives |
|---|---|
| S01B | The app shell, the design tokens as CSS variables, the static file layout under `organon/web/static/` |

No server operation is needed.

## 3. Architecture slice

Component: `CMP_RenderPipeline`.
Read first: [web-interface.md §3 and §4](../../architecture/web-interface.md), [decision 0019](../../decisions/0019-web-stack.md), the design system page of `docs/design/` (D0) for the code, table and formula styles.

### 3.1 Module `organon/web/static/js/render.js`

```text
export function renderMarkdown(container: HTMLElement, markdown: string,
                               options?: { fenceRenderers?: Record<string, FenceRenderer> }): void
export function wrapWideBlocks(container: HTMLElement): number     number of wrappers made
export const FENCE_PLACEHOLDER_ATTR = "data-fence-lang"
```

| Rule | Detail | Requirement |
|---|---|---|
| Parser | markdown-it with `html: false`, `linkify: false`, `typographer: false`, `breaks: false`. Tables are the GFM tables of markdown-it | `SYS_STUDY_RichText` |
| Raw HTML | Off: `<script>`, `<img onerror>` and every other tag in the source show as text | `SYS_STUDY_RichText` |
| Links | `http` and `https` links get `target="_blank"` and `rel="noopener noreferrer"`. Other schemes than `http`, `https`, `mailto` and relative paths are not links (markdown-it `validateLink`) | |
| Math | After the HTML is in the container, KaTeX auto-render with the delimiters `$$…$$` (display) and `$…$` (inline), `throwOnError: false`, ignored tags `pre`, `code`, `script`, `noscript`, `style`, `textarea`. A formula that KaTeX cannot parse shows its source in red with the class `katex-error` | `SYS_STUDY_RichText` |
| Code | A fenced block whose language highlight.js knows is highlighted (`hljs` classes). A fenced block with a language in `fenceRenderers` becomes `<div data-fence-lang="<lang>">` with the source as text; S15B hydrates it. Any other fenced block is `<pre><code class="language-<lang>">` with the source as text | `SYS_STUDY_RichText` |
| Wide blocks | `wrapWideBlocks` wraps each `table`, `pre`, `.katex-display` and `[data-fence-lang]` in `<div class="wide-block" role="region" tabindex="0" aria-label="<Table, Code or Formula>" data-testid="wide-block">`. CSS: `.wide-block { max-width: 100%; overflow-x: auto; }`. `renderMarkdown` calls it at its end | `SYS_STUDY_WideBlocks` |
| Page width | No rendered element makes the page wider than the screen: long words and URLs in text break (`overflow-wrap: anywhere`); images get `max-width: 100%` | `SYS_STUDY_WideBlocks`, `SYS_STUDY_PhoneLayout` |
| Offline | All libraries, styles and KaTeX fonts load from `/vendor/...` on the server; nothing from another host | |

### 3.2 Vendored files

`organon/web/static/vendor/` with the license file of each library next to it:

| Library | Version | Files |
|---|---|---|
| markdown-it | 15.0.3 | `markdown-it/markdown-it.min.js` (the UMD file of the npm package `dist/`), `markdown-it/LICENSE` |
| KaTeX | 0.19.1 | `katex/katex.min.js`, `katex/contrib/auto-render.min.js`, `katex/katex.min.css`, `katex/fonts/*.woff2`, `katex/LICENSE` |
| highlight.js | 11.12.0 (npm package `@highlightjs/cdn-assets`) | `highlight/highlight.min.js`, `highlight/styles/github.min.css`, `highlight/styles/github-dark.min.css`, `highlight/LICENSE` |

`tools/vendor/fetch-render-libs.sh` downloads the three npm tarballs from `https://registry.npmjs.org/`, checks each against the `dist.integrity` value of the registry, and copies the files above. It is run once by the implementer; the files are committed. The install never runs it.

The libraries are classic scripts that set `window.markdownit`, `window.katex`, `window.renderMathInElement` and `window.hljs`. `index.html` loads them with `<script defer>` before the modules. `render.js` reads them from `window`.

### 3.3 Check page

`organon/web/static/dev/render-check.html` loads the shell styles, the vendored files and `render.js`, fetches `organon/web/static/dev/render-sample.md` and renders it into `<main data-testid="render-check">`.
`render-sample.md` contains, in this order:

1. A heading and a paragraph with the inline formulas `$a^2 + b^2 = c^2$` and `$e^{i\pi} + 1 = 0$`.
2. A display formula of more than 1,400 CSS pixels at the default size: `$$\sum_{k=1}^{40} \frac{x_k^2 + y_k^2 + z_k^2}{\sqrt{1 + k}} + …$$` (40 written terms).
3. A heading "Wide table" and a Markdown table of 30 columns with the headers `column_01` to `column_30` and two rows.
4. A fenced `python` block with one line of 300 characters.
5. A fenced `abc` block (a language without a highlight.js grammar and without a renderer).
6. The raw HTML `<script>window.__pwned = 1</script>` and `<img src="x" onerror="window.__pwned = 2">` on their own lines.
7. A link to `https://example.org/` (it must not load anything).

### 3.4 Must not change

The shell modules of S01B (only `index.html` gets the vendored script tags), any server code, `pscpp/web/`, `tools/verify/`, `tests/fixtures/corpus/`.

## 4. Frameworks and libraries

markdown-it 15.0.3, KaTeX 0.19.1, highlight.js 11.12.0 (as files). Tests: Playwright 1.65.3 (`dev` extra). No Node.js at install.

## 5. Files to create or change

```text
organon/web/static/js/render.js
organon/web/static/css/render.css
organon/web/static/vendor/markdown-it/...  organon/web/static/vendor/katex/...  organon/web/static/vendor/highlight/...
organon/web/static/dev/render-check.html
organon/web/static/dev/render-sample.md
organon/web/static/index.html             script tags of the vendored files
tools/vendor/fetch-render-libs.sh
tests/e2e/test_render.py
```

## 6. Tests to write first

| Test | Proves |
|---|---|
| `test_render.py::test_raw_html_is_text` | After render, `window.__pwned` is undefined and the text `<script>` is visible in the page |
| `test_render.py::test_math_renders_inline_and_display` | Three `.katex` elements; one `.katex-display`; no `.katex-error` |
| `test_render.py::test_known_language_is_highlighted` | The `python` block has elements with a class that starts with `hljs-` |
| `test_render.py::test_unknown_fence_shows_as_code` | One `pre code.language-abc` with the source text |
| `test_render.py::test_fence_renderer_option_makes_placeholder` | With `fenceRenderers: {abc: …}`, the block is `[data-fence-lang=abc]` |
| `test_render.py::test_wide_blocks_wrapped_and_scroll` | At 360 pixels: each `table`, `pre` and `.katex-display` is inside a `.wide-block`; the table block has `scrollWidth > clientWidth`; the page has `scrollWidth <= innerWidth` |
| `test_render.py::test_no_request_to_other_hosts` | Every request of the page goes to the test server |

## 7. VALs

Setup: [protocol §3](../verification-protocol.md#3-setup-from-a-clean-clone) with `STEP=S07C`, then `serve.sh start`.

```gherkin
Scenario: VAL_DEV_S07C_1 Markdown, math, code and tables render with local files only
  # covers: SYS_STUDY_RichText
  Given the server runs
  When the learner opens the render check page on a computer and on phones
  Then the page shows 3 rendered formulas without errors, a highlighted Python block, a table, and the abc block as plain code
  And no request goes to another host and the console has no error
```

```bash
run_val.sh VAL_DEV_S07C_1 -- "browse.py --val VAL_DEV_S07C_1 --do goto:/dev/render-check.html --do 'expect-visible:[data-testid=render-check] table' --do \"eval:document.querySelectorAll('.katex').length=3\" --do \"eval:document.querySelectorAll('.katex-display').length=1\" --do \"eval:document.querySelectorAll('.katex-error').length=0\" --do \"eval:document.querySelectorAll('pre code [class^=hljs-]').length > 0=true\" --do 'expect-count:pre code.language-abc=1' --do check:no-external --do check:console-clean --do check:axe --do shot:render"
```

Pass condition: exit 0 and four screenshots `render-<profile>.png`.

```gherkin
Scenario: VAL_DEV_S07C_2 Raw HTML in the Markdown does not run
  # covers: SYS_STUDY_RichText
  Given the sample has a script tag and an image with an onerror handler
  When the page renders it
  Then window.__pwned is not set, no img element exists in the rendered content, and the script tag shows as text
```

```bash
run_val.sh VAL_DEV_S07C_2 -- "browse.py --val VAL_DEV_S07C_2 --do goto:/dev/render-check.html --do 'expect-visible:[data-testid=render-check] table' --do \"eval:typeof window.__pwned === 'undefined'=true\" --do \"eval:document.querySelectorAll('[data-testid=render-check] img').length=0\" --do 'expect-text:[data-testid=render-check]=<script>window.__pwned = 1</script>' --do check:no-external"
```

Pass condition: exit 0.

```gherkin
Scenario: VAL_DEV_S07C_3 Wide blocks scroll sideways and the page keeps the screen width
  # covers: SYS_STUDY_WideBlocks
  Given the sample has a 30-column table, a long code line and a long display formula
  When the learner opens the page on a 360-pixel phone, a Pixel 7 and an iPhone 14, and on a computer
  Then the page width equals the screen width
  And the table, the code and the formula are each in a wide block that can scroll sideways
```

```bash
run_val.sh VAL_DEV_S07C_3 -- "browse.py --val VAL_DEV_S07C_3 --do goto:/dev/render-check.html --do 'expect-visible:[data-testid=render-check] table' --do check:fits-width --do \"eval:[...document.querySelectorAll('[data-testid=render-check] table, [data-testid=render-check] pre, [data-testid=render-check] .katex-display')].every(e => e.closest('.wide-block'))=true\" --do \"eval:[...document.querySelectorAll('.wide-block')].every(b => getComputedStyle(b).overflowX === 'auto')=true\" --do \"eval:(b => { b.scrollLeft = 200; return b.scrollLeft > 0; })(document.querySelector('[data-testid=render-check] table').closest('.wide-block'))=true\" --do check:fits-width --do shot:wide"
```

Pass condition: exit 0 and four screenshots `wide-<profile>.png`. The table is wider than 1,280 pixels, so the scroll check also holds on `desktop`.

```gherkin
Scenario: VAL_DEV_S07C_4 The vendored files have their licenses and the tests pass
  # covers: SYS_STUDY_RichText, SYS_STUDY_WideBlocks
  Given the clean clone
  When the verifier lists the vendored folders and runs pytest
  Then each library folder has a license file and no test fails
```

```bash
run_val.sh VAL_DEV_S07C_4.1 -- "for d in markdown-it katex highlight; do ls organon/web/static/vendor/\$d/ | grep -qi license || exit 1; done"
run_val.sh VAL_DEV_S07C_4.2 -- "python -m pytest -q tests testes"
```

Pass condition: each command exits 0.

After the last VAL: `serve.sh stop`.

## 8. Out of scope

- Renderer plugins in frames for other fence languages (S15B).
- Item media: images, regions, audio and video ranges, 3D models (S14C).
- The sections that use the module (S06C, S07D and later).
