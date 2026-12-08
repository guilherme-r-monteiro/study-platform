# S15B: Renderer plugins for fenced blocks

Wave 4. Model class: low-budget implementer (routing of fences to frames). Size: S. Slice: 15.

## 1. Goal

Show a fenced Markdown block whose language has a renderer plugin enabled for the active path in a sandboxed frame. Show a block without a renderer as code.
After this step an agent can add a renderer (for example music notation or timing diagrams) with the kit, install it, enable it for one path, and use its fence language in units, items and answers.

- System requirements delivered: `SYS_STUDY_RichText` (the fenced-block part: "render each fenced block with the renderer registered for its language").
- Acceptance scenarios moved forward: `VAL_STUDY_SetUpPathWithAgent`, `VAL_STUDY_ItemTracesToSource` (rich text in units and items).

## 2. Depends on

| Step | What it gives |
|---|---|
| S07C | `organon/web/static/js/render.js` with `renderMarkdown(source, options) -> HTMLElement` (markdown-it, KaTeX, highlight.js, wide blocks), and its built-in fence handling for `math` and code |
| S02C | `mountFrame` of the frame host and the plugin file route |
| S02D | `install_plugin`, `enable_plugin`, `path_plugin` and `_test/create_path_row`, which `get_renderers` and the VALs use |

## 3. Architecture slice

Components: `CMP_RenderPipeline`, `CMP_FrameHost`, `CMP_PluginHost` (one read operation). Read first: [plugin-architecture.md §4.4](../../architecture/plugin-architecture.md), [web-interface.md §3](../../architecture/web-interface.md), `plugin-kit/contracts/renderer.md`.

### 3.1 Operation

| Operation | Who | Input | Output |
|---|---|---|---|
| `get_renderers` | W | `{"subject_id", "path_id"}` | `{"renderers": [{"plugin_id", "version", "languages": [str], "view_url"}]}`: renderer plugins enabled for the path and `confirmed`. When two renderers take one language, the one enabled last wins |

### 3.2 Render rule

`render.js` gets the option `renderers: {<language>: {view_url, plugin_id, version}}`:

| Fence language | Result |
|---|---|
| `math`, empty, or a language of highlight.js | The built-in handling of S07C, in the page |
| A language in `options.renderers` | A `<div class="renderer-block" data-renderer="<plugin_id>" data-testid="renderer-<language>">`; `mountFrame` with `init = {"language", "source", "theme"}`; the frame height follows `resize`; an `error` message replaces the frame with the code block and a note "Renderer error: <message>" in `data-testid="renderer-error"` |
| Any other language | A code block `<pre><code class="language-<language>">` with the source as text (`data-testid="code-<language>"`) |

The frame of a renderer is lazy: it mounts when the block enters the screen (`IntersectionObserver`), so a long unit loads fast. A block wider than the screen scrolls inside its own box (`SYS_STUDY_WideBlocks`, S07C).

`organon/web/static/js/renderers.js`: `loadRenderers(subjectId, pathId) -> Promise<map>`; calls `get_renderers` once per page and keeps the map.

### 3.3 Test page

`/_test/render.html?subject=<id>&path=<id>&src=<URL-encoded Markdown>`, only in test mode: calls `loadRenderers`, then `renderMarkdown(src, {renderers})` into `<main data-section="test-render">`, and sets `data-testid="render-status"` to `done` when each visible renderer frame sent `ready` or `error`.

### 3.4 Must not change

`organon/web/static/js/frame-host.js`, the built-in handling of `render.js` for `math` and code, `organon/plugins/install.py`, `plugin-kit/contracts/`, `pscpp/`, `testes/`, `tools/verify/`, `tests/fixtures/corpus/`.

## 4. Frameworks and libraries

No new library. markdown-it 15.0.3, KaTeX 0.19.1 and highlight.js 11.12.0 come from S07C.

## 5. Files to create or change

```text
organon/web/static/js/render.js        the renderers option
organon/web/static/js/renderers.js
organon/ops/plugins.py                 get_renderers
organon/ops/testing.py  organon/web/static/test/render.html
plugin-kit/contracts/renderer.md       how a fence reaches a renderer
tests/integration/test_get_renderers.py
tests/e2e/test_renderer_blocks.py
```

## 6. Tests to write first

| Test | Proves |
|---|---|
| `test_get_renderers.py::test_only_enabled_confirmed_renderers` | A renderer enabled for path A shows for A and not for B |
| `test_get_renderers.py::test_last_enabled_wins_for_one_language` | Two renderers of one language give the one enabled last |
| `test_renderer_blocks.py::test_known_language_in_frame` | A ` ```upper ` block becomes a frame whose text is upper case |
| `test_renderer_blocks.py::test_unknown_language_as_code` | A ` ```abc ` block without a renderer is a `pre code` with the source |
| `test_renderer_blocks.py::test_renderer_error_falls_back_to_code` | A renderer that sends `error` shows the code and the error note |

## 7. VALs

Setup: [protocol §3](../verification-protocol.md#3-setup-from-a-clean-clone) with `STEP=S15B`, `serve.sh start`, SEED_SUBJECT, then:

```bash
printf '%s' '{"steps": [{"op": "_test/create_path_row", "body": {"subject_id": "${subject}", "path_id": "path-a", "title": "Path A"}}, {"op": "_test/create_path_row", "body": {"subject_id": "${subject}", "path_id": "path-b", "title": "Path B"}}]}' > "$WORK/seed_rows.json"
apiseq.py "$WORK/seed_rows.json" --vars "$EVIDENCE/vars.json"
export SUBJECT=$(jq -r .subject "$EVIDENCE/vars.json")
mkdir -p "$WORK/plugins"
organon plugin new --kind renderer --id upper-renderer --dest "$WORK/plugins"
cat > "$WORK/install.json" <<JSON
{"steps": [
  {"op": "install_plugin", "body": {"source_path": "$WORK/plugins/upper-renderer"}, "expect": ".state == \"confirmed\""},
  {"op": "enable_plugin", "body": {"subject_id": "$SUBJECT", "path_id": "path-a", "plugin_id": "upper-renderer", "major": 1}}
]}
JSON
apiseq.py "$WORK/install.json" --vars "$EVIDENCE/vars.json"
MD=$(python -c "import urllib.parse; print(urllib.parse.quote('# Prueba\n\n\`\`\`upper\nen un lugar de la mancha\n\`\`\`\n\n\`\`\`abc\nX:1\nK:C\nCDEF|\n\`\`\`\n\n\`\`\`python\nprint(1)\n\`\`\`\n'))")
export MD
```

```gherkin
Scenario: VAL_DEV_S15B_1 The catalog of renderers follows the path
  # covers: SYS_STUDY_RichText
  Given the upper renderer enabled for path A only
  When the web interface asks for the renderers of each path
  Then path A lists the language upper and path B lists none
```

```bash
run_val.sh VAL_DEV_S15B_1 -- "curl -sf -X POST -H 'content-type: application/json' -d '{\"subject_id\": \"$SUBJECT\", \"path_id\": \"path-a\"}' http://127.0.0.1:$ORGANON_PORT/api/v1/get_renderers | jq -e '.renderers | map(.languages[]) | index(\"upper\") != null' && curl -sf -X POST -H 'content-type: application/json' -d '{\"subject_id\": \"$SUBJECT\", \"path_id\": \"path-b\"}' http://127.0.0.1:$ORGANON_PORT/api/v1/get_renderers | jq -e '.renderers == []'"
```

Pass condition: exit 0.

```gherkin
Scenario: VAL_DEV_S15B_2 A block with a renderer shows in a frame; a block without one shows as code, on each profile
  # covers: SYS_STUDY_RichText
  Given a Markdown text with an upper block, an abc block and a python block
  When the page renders it for path A
  Then the upper block is a frame with the text in upper case, the abc block is code, and the page fits the screen
```

```bash
run_val.sh VAL_DEV_S15B_2 -- "browse.py --val VAL_DEV_S15B_2 --do \"goto:/_test/render.html?subject=$SUBJECT&path=path-a&src=$MD\" --do 'expect-text:[data-testid=render-status]=done' --do 'expect-count:[data-testid=renderer-upper] iframe[sandbox=allow-scripts]=1' --do 'expect-text:[data-testid=code-abc]=CDEF|' --do 'expect-count:[data-testid=renderer-abc]=0' --do 'check:fits-width' --do 'check:touch-targets' --do 'check:console-clean' --do 'check:axe' --do 'check:no-external' --do 'shot:render'"
run_val.sh VAL_DEV_S15B_2.2 -- python - <<'PY'
import os
from playwright.sync_api import sync_playwright
url = f"http://127.0.0.1:{os.environ['ORGANON_PORT']}/_test/render.html?subject={os.environ['SUBJECT']}&path=path-a&src={os.environ['MD']}"
with sync_playwright() as p:
    for launcher, device in [(p.chromium, p.devices["Pixel 7"]), (p.webkit, p.devices["iPhone 14"])]:
        b = launcher.launch()
        pg = b.new_context(**device).new_page()
        pg.goto(url)
        pg.get_by_test_id("render-status").filter(has_text="done").wait_for()
        fr = [f for f in pg.frames if f != pg.main_frame][0]
        assert "EN UN LUGAR DE LA MANCHA" in fr.inner_text("body"), fr.inner_text("body")
        b.close()
print("ok")
PY
```

Pass condition: each command exits 0; the last line of the second `out.txt` is `ok`.

```gherkin
Scenario: VAL_DEV_S15B_3 The same text for path B shows every unknown fence as code
  # covers: SYS_STUDY_RichText
  Given path B without a renderer
  When the page renders the same text for path B
  Then there is no frame and the upper block is code
```

```bash
run_val.sh VAL_DEV_S15B_3 -- "browse.py --val VAL_DEV_S15B_3 --profiles desktop,phone360 --do \"goto:/_test/render.html?subject=$SUBJECT&path=path-b&src=$MD\" --do 'expect-text:[data-testid=render-status]=done' --do 'expect-count:iframe=0' --do 'expect-text:[data-testid=code-upper]=en un lugar de la mancha' --do 'check:fits-width' --do 'shot:no-renderer'"
```

Pass condition: exit 0.

```gherkin
Scenario: VAL_DEV_S15B_4 The tests pass
  # covers: SYS_STUDY_RichText
  When the verifier runs pytest
  Then no test fails
```

```bash
run_val.sh VAL_DEV_S15B_4 -- "python -m pytest -q tests testes"
```

Pass condition: exit 0. After the last VAL: `serve.sh stop`.

## 8. Out of scope

- Built-in rendering of Markdown, math, code and tables (S07C).
- Rendering in the Read, item and source link views (S07D, S06C); they call `renderMarkdown` with the renderers map.
- A built-in renderer plugin; the kit template is the example.
