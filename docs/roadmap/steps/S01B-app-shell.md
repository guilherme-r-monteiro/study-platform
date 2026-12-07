# S01B: App shell from the approved design

Wave 2. Model class: low-budget implementer (the mockups and the tokens give each choice). Size: M. Slice: 1.

## 1. Goal

Build the app shell of the web interface from the approved design of D0: the navigation for the computer and for the phone, the layout, the design tokens as CSS variables, an empty page for each section, the API client, the device kind and the active context.
After this step each section page opens from the navigation and fits 360 CSS pixels. Each later UI step fills one or more of these pages.

- System requirements delivered: `SYS_STUDY_PhoneLayout`.
- Acceptance scenarios moved forward: `VAL_STUDY_PhoneSession` (layout).

## 2. Depends on

| Step | What it gives |
|---|---|
| D0 | `docs/design/tokens.css`, `docs/design/design-system.html`, the screens and the approval |
| S01A | The server, the static mount at `/` from `organon/web/static/`, the operation registry, `list_subjects` |

## 3. Architecture slice

Component: `CMP_WebShell`. Read first: [web-interface.md §1, §2 and §4](../../architecture/web-interface.md), [decision 0019](../../decisions/0019-web-stack.md), the D0 screens, the [README §8.1](../README.md#81-interface-ledger) row "Web routes".

### 3.1 Browser modules

Plain ES modules, no build step, no framework, no library from another host.

| Module | Public interface |
|---|---|
| `organon/web/static/index.html` | One page: `<link>` to `css/tokens.css` and `css/app.css`; `<nav data-testid="nav">`; `<div id="view">`; `<script type="module" src="js/main.js">`; `<html lang="en">`; viewport meta `width=device-width, initial-scale=1` |
| `organon/web/static/css/tokens.css` | Byte copy of `docs/design/tokens.css` |
| `organon/web/static/css/app.css` | Layout and components of the design system, with values only from the tokens. One column below 600 px. Each `a`, `button`, `input`, `select`, `summary` at least `var(--touch-min)` high and wide. `.scroll-x { overflow-x: auto; max-width: 100%; }` for wide blocks |
| `organon/web/static/js/api.js` | `call(op: string, body: object) -> Promise<object>`: `POST /api/v1/<op>` with JSON; on a status other than 200 it throws `ApiError {status, errors}`. A network failure throws `ApiError {status: 0, errors: [{"code": "offline"}]}` |
| `organon/web/static/js/offline.js` | `startOfflineBanner()`: shows `<div role="status" data-testid="offline-banner">` with the text "No connection to the computer. Your answers are not saved until the connection comes back." on the `offline` event of `window` and on each `ApiError` with status 0; hides it on the `online` event and on the next successful call. The banner never covers the navigation |
| `organon/web/static/js/state.js` | `deviceKind() -> "phone" or "computer"`: `"phone"` when `window.innerWidth < 600` or `matchMedia("(pointer: coarse)").matches`; `activeContext() -> Promise<{subject_id, path_id}>`: calls `get_active` |
| `organon/web/static/js/router.js` | `start(routes)`: reads `location.hash`, matches the patterns of §3.2, calls `render(main, params)` of the section module; unknown hash goes to `#/today` |
| `organon/web/static/js/nav.js` | Builds the navigation of §3.3 into `nav`; marks the current item with `aria-current="page"` |
| `organon/web/static/js/sections/<name>.js` | One module per section: `export function render(main, params)`. In this step each one writes a heading (`h1`) with the section name and the empty state of the design system with `data-testid="empty-<name>"` |
| `organon/web/static/js/main.js` | Starts the router, the navigation and the offline banner |

### 3.2 Routes and sections

Each route renders `<main data-section="<name>">` inside `#view`.

| Route | Section name | Module |
|---|---|---|
| `#/today` | `today` | `sections/today.js` |
| `#/read/<unit_id>` | `read` | `sections/read.js` |
| `#/listen` | `listen` | `sections/listen.js` |
| `#/watch/<unit_id>` | `watch` | `sections/watch.js` |
| `#/review` | `review` | `sections/review.js` |
| `#/recall/<unit_id>` | `recall` | `sections/recall.js` |
| `#/write/<unit_id>` | `write` | `sections/write.js` |
| `#/item/<item_id>` | `item` | `sections/item.js` |
| `#/practice` | `practice` | `sections/practice.js` |
| `#/progress` | `progress` | `sections/progress.js` |
| `#/history/item/<item_id>`, `#/history/unit/<unit_id>` | `history` | `sections/history.js` |
| `#/plan` | `plan` | `sections/plan.js` |
| `#/corpus` | `corpus` | `sections/corpus.js` |
| `#/source/<item_id>` | `source` | `sections/source.js` |
| `#/paths` | `paths` | `sections/paths.js` |
| `#/paths/plugins` | `plugins` | `sections/plugins.js` |

A route with a parameter and no value (for example `#/read/`) renders the empty state with a link to `#/corpus`.

### 3.3 Navigation

| Width | Navigation | Items |
|---|---|---|
| 600 px and wider | Side navigation of the design | `today`, `review`, `listen`, `practice`, `progress`, `plan`, `corpus`, `paths` |
| Below 600 px | Bottom bar of the design, height `var(--nav-height-phone)` | `today`, `review`, `practice`, `progress`, and a "More" button `data-testid="nav-more"` that opens a sheet with `listen`, `plan`, `corpus`, `paths` |

Each item is an `a` with `href="#/<name>"` and `data-nav="<name>"`. In the phone layout, items of the sheet exist in the DOM only while the sheet is open.

### 3.4 Server operation

| Operation | Who | Writes | Input | Output |
|---|---|---|---|---|
| `get_active` | W | no | `{}` | `{"subject_id": str or null, "path_id": str or null}`: the active path of `registry.json` when it has one; else the first subject of the registry with `path_id` null; else both null |

Module: `organon/ops/active.py`. It reads `RegistryFile.active()` and `RegistryFile.subjects()` of S01A.

### 3.5 Must not change

`organon/api/`, `organon/store/`, `organon/jobs/` (except the registration of `get_active`), `pscpp/`, `painel/`, `testes/`, `docs/design/`, `tools/verify/`, `tests/fixtures/corpus/`.

## 4. Frameworks and libraries

No new Python package. No browser library. Tests use pytest 9.2.0 and Playwright 1.65.3 (the `dev` extra of S01A).

## 5. Files to create or change

```text
organon/web/static/js/offline.js
organon/web/static/index.html
organon/web/static/css/tokens.css  organon/web/static/css/app.css
organon/web/static/js/api.js  state.js  router.js  nav.js  main.js
organon/web/static/js/sections/today.js  read.js  listen.js  watch.js  review.js  recall.js  write.js
organon/web/static/js/sections/item.js  practice.js  progress.js  history.js  plan.js  corpus.js
organon/web/static/js/sections/source.js  paths.js  plugins.js
organon/ops/active.py
tests/integration/test_get_active.py
tests/e2e/conftest.py           starts organon serve on a free port with a temporary ORGANON_HOME
tests/e2e/test_shell.py
```

## 6. Tests to write first

| Test | Proves |
|---|---|
| `test_get_active.py::test_no_subject_gives_nulls` | An empty registry gives both nulls |
| `test_get_active.py::test_first_subject_without_active_path` | After `create_subject`, `subject_id` is that subject and `path_id` is null |
| `test_shell.py::test_tokens_file_equals_design_tokens` | `organon/web/static/css/tokens.css` is a byte copy of `docs/design/tokens.css` |
| `test_shell.py::test_each_route_renders_its_section` | For each route of §3.2, `main[data-section]` has the expected name |
| `test_shell.py::test_offline_banner_follows_the_network` | With the context offline the banner is visible; back online it is hidden |
| `test_shell.py::test_unknown_hash_goes_to_today` | `#/nothing` renders `today` |
| `test_shell.py::test_phone_bar_and_more_sheet` | At 360 px the bar has four items and `nav-more`; the sheet shows the other four |
| `test_shell.py::test_each_page_fits_360` | For each route at 360 px, `scrollWidth <= innerWidth` |
| `test_shell.py::test_device_kind` | `deviceKind()` is `phone` at 360 px with touch and `computer` at 1280 px with a mouse |
| `test_shell.py::test_api_error_has_errors_list` | `call("create_subject", {})` rejects with `status` 422 and a non-empty `errors` |

## 7. VALs

Setup: [protocol §3](../verification-protocol.md#3-setup-from-a-clean-clone) with `STEP=S01B`, then `serve.sh start` and SEED_SUBJECT of [protocol §7.3](../verification-protocol.md#73-seeds) saved as `$WORK/seed_subject.json`.

```bash
apiseq.py $WORK/seed_subject.json --vars $EVIDENCE/vars.json
```

```gherkin
Scenario: VAL_DEV_S01B_1 Each section page opens and fits 360 pixels
  # covers: SYS_STUDY_PhoneLayout
  Given the server runs
  When the verifier opens each route at the four profiles
  Then each route renders its section, fits the width, passes axe and loads nothing from other hosts
```

```bash
for r in today read/ listen watch/ review recall/ write/ item/ practice progress history/unit/ plan corpus source/ paths paths/plugins; do
  n=$(echo "$r" | sed 's#/$##; s#history/unit#history#; s#paths/plugins#plugins#')
  run_val.sh "VAL_DEV_S01B_1.$n" -- "browse.py --val VAL_DEV_S01B_1 --do goto:/#/$r --do expect-visible:main[data-section=$n] --do check:fits-width --do check:touch-targets --do check:axe --do check:no-external --do check:console-clean --do shot:$n"
done
```

Pass condition: each of the 16 commands exits 0. The evidence folder has 64 screenshots.

```gherkin
Scenario: VAL_DEV_S01B_2 The computer navigation opens each section
  # covers: SYS_STUDY_PhoneLayout
  Given the computer profile
  When the verifier clicks each navigation item
  Then the section of the item opens and the item is marked current
```

```bash
for n in today review listen practice progress plan corpus paths; do
  run_val.sh "VAL_DEV_S01B_2.$n" -- "browse.py --val VAL_DEV_S01B_2 --profiles desktop --do goto:/ --do click:[data-nav=$n] --do expect-visible:main[data-section=$n] --do expect-count:[data-nav=$n][aria-current=page]=1"
done
```

Pass condition: each of the 8 commands exits 0.

```gherkin
Scenario: VAL_DEV_S01B_3 The phone navigation works with touch
  # covers: SYS_STUDY_PhoneLayout
  Given a phone profile
  When the verifier taps each bar item, then opens "More" and taps each sheet item
  Then each section opens
```

```bash
for n in today review practice progress; do
  run_val.sh "VAL_DEV_S01B_3.$n" -- "browse.py --val VAL_DEV_S01B_3 --profiles phone360,pixel7,iphone14 --do goto:/ --do tap:[data-nav=$n] --do expect-visible:main[data-section=$n] --do check:touch-targets"
done
for n in listen plan corpus paths; do
  run_val.sh "VAL_DEV_S01B_3.$n" -- "browse.py --val VAL_DEV_S01B_3 --profiles phone360,pixel7,iphone14 --do goto:/ --do tap:[data-testid=nav-more] --do tap:[data-nav=$n] --do expect-visible:main[data-section=$n] --do shot:more-$n"
done
```

Pass condition: each of the 8 commands exits 0.

```gherkin
Scenario: VAL_DEV_S01B_4 The shell uses the approved tokens
  # covers: SYS_STUDY_PhoneLayout
  Given the clean clone
  When the verifier compares the token files and reads a computed token
  Then the files are equal and the touch size is 44px in the page
```

```bash
run_val.sh VAL_DEV_S01B_4.1 -- "cmp docs/design/tokens.css organon/web/static/css/tokens.css"
run_val.sh VAL_DEV_S01B_4.2 -- "browse.py --val VAL_DEV_S01B_4 --profiles desktop,phone360 --do goto:/ --do 'eval:getComputedStyle(document.documentElement).getPropertyValue(\"--touch-min\").trim()=\"44px\"'"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S01B_5 The page knows the device kind and the active subject
  # covers: SYS_STUDY_PhoneLayout
  Given a subject exists
  When the verifier evaluates the shell modules
  Then the device kind fits the profile and the active subject is the first subject of the registry
```

```bash
S=$(jq -r .subject $EVIDENCE/vars.json)
run_val.sh VAL_DEV_S01B_5.1 -- "browse.py --val VAL_DEV_S01B_5 --profiles phone360 --do goto:/ --do 'eval:import(\"/js/state.js\").then(m => m.deviceKind())=\"phone\"'"
run_val.sh VAL_DEV_S01B_5.2 -- "browse.py --val VAL_DEV_S01B_5 --profiles desktop --do goto:/ --do 'eval:import(\"/js/state.js\").then(m => m.deviceKind())=\"computer\"'"
run_val.sh VAL_DEV_S01B_5.3 -- "F=\$(curl -sf -X POST -H 'content-type: application/json' -d '{}' http://127.0.0.1:$ORGANON_PORT/api/v1/list_subjects | jq -r '.subjects[0].subject_id'); curl -sf -X POST -H 'content-type: application/json' -d '{}' http://127.0.0.1:$ORGANON_PORT/api/v1/get_active | jq -e --arg f \"\$F\" --arg s $S '.subject_id == \$f and .path_id == null and (\$s != \"\")'"
```

Pass condition: each command exits 0. `eval` awaits a returned promise.

```gherkin
Scenario: VAL_DEV_S01B_6 The shell tests pass
  # covers: SYS_STUDY_PhoneLayout
  Given the clean clone with the browsers installed
  When the verifier runs pytest
  Then no test fails
```

```bash
run_val.sh VAL_DEV_S01B_6 -- "python -m pytest -q tests testes"
```

Pass condition: exit 0.

After the last VAL: `serve.sh stop`.

```gherkin
Scenario: VAL_DEV_S01B_7 The shell shows when the phone loses the connection to the computer
  # covers: SYS_STUDY_PhoneLayout
  Given the shell is open on each profile
  When the network of the browser goes off and then on again
  Then the offline banner shows while the network is off, fits the screen, and hides again
```

```bash
run_val.sh VAL_DEV_S01B_7 -- "browse.py --val VAL_DEV_S01B_7 --do goto:/#/today --do expect-hidden:[data-testid=offline-banner] --do offline:on --do expect-visible:[data-testid=offline-banner] --do check:fits-width --do check:axe --do shot:offline --do offline:off --do expect-hidden:[data-testid=offline-banner]"
```

Pass condition: exit 0 and four screenshots `offline-<profile>.png`.

```gherkin
Scenario: VAL_DEV_S01B_8 The phone top bar of the design shows on the phone and not on the computer
  # covers: SYS_STUDY_PhoneLayout
  Given the shell is open
  When the verifier opens it at the phone and the computer profiles
  Then the top bar with the brand and the menu button shows at phone width and is hidden at computer width
```

```bash
run_val.sh VAL_DEV_S01B_8.1 -- "browse.py --val VAL_DEV_S01B_8 --profiles phone360,pixel7,iphone14 --do goto:/#/today --do expect-visible:[data-testid=topbar] --do expect-visible:[data-testid=topbar-menu] --do check:touch-targets --do shot:topbar"
run_val.sh VAL_DEV_S01B_8.2 -- "browse.py --val VAL_DEV_S01B_8 --profiles desktop --do goto:/#/today --do expect-hidden:[data-testid=topbar]"
```

Pass condition: each command exits 0.

## 8. Out of scope

- The content of each section: later steps fill them (S03E Corpus, S04B Watch, S06C Path setup and Source link, S07D Today, Read, Review and Item, and so on).
- The heartbeat (S10A), the render pipeline (S07C), the frame host (S02C), the plugin confirmation view (S02D fills `plugins.js`).
- The fast start budget of the first item (S07D).
