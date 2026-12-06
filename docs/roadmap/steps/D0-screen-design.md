# D0: Screen design: mockups and design system

Wave 0. Model class: strong model (the learner must approve the design; taste and consistency need a strong model). Size: M. Slice: 0.

## 1. Goal

Give the mockups of the main screens and a small design system, for the computer and for the phone, and get the approval of the learner before any UI code starts.
The design work itself is in a separate PR (branch `fm/study-platform-design`). This step file is the acceptance gate for that PR: it names the files that the design must deliver, the rules that each file must meet, and the VALs that prove them.

- System requirements delivered: none. The step prepares `SYS_STUDY_PhoneLayout`, `SYS_STUDY_WideBlocks` and the section views of [web-interface.md](../../architecture/web-interface.md).
- Acceptance scenarios moved forward: `VAL_STUDY_PhoneSession` (layout) and the browser checks of all scenarios.

## 2. Depends on

Nothing. It can run at the same time as F0. Its VALs use the verification kit of F0, so the verifier runs them after F0 merges.

## 3. Architecture slice

### 3.1 What the design must give

Read first: [concept-of-operations.md §2](../../concept/concept-of-operations.md#2-section-map), [web-interface.md](../../architecture/web-interface.md), [decision 0016](../../decisions/0016-plugin-isolation.md) (the confirmation of plugins with a server part), [decision 0019](../../decisions/0019-web-stack.md).

| File | Content |
|---|---|
| `docs/design/design-system.html` | Colors, type, spacing, radius, the touch target size, and the components: card, button (primary, secondary, danger), item frame, feedback panel (correct, wrong, partial), rating buttons (1 to 4), chart (line with target), navigation for the computer and for the phone, empty state, warning banner. Each component shows once with its `data-component="<name>"` attribute |
| `docs/design/tokens.css` | The tokens as CSS custom properties on `:root` (§3.2). Each mockup and `design-system.html` load this file and use only these values |
| `docs/design/screens/today.html` | Today: the first item of the prepared session, the next items, the tasks of the day |
| `docs/design/screens/read.html` | Read: unit text with a formula, a table wider than the phone, a code block, a figure, the source link |
| `docs/design/screens/listen.html` | Listen: player with speed, ±15 s, the narration text and the source link |
| `docs/design/screens/review.html` | Review cards: prompt, "Show answer", answer, four rating buttons |
| `docs/design/screens/recall.html` | Record recall: recorder, transcript, the list of idea units to mark |
| `docs/design/screens/item.html` | An item view in a frame (a choice item), confidence "sure" or "not sure", feedback with the correct answer and the source link, the flag control |
| `docs/design/screens/practice.html` | Practice: code editor with test results, a rubric with levels, a file input for a photo |
| `docs/design/screens/progress.html` | Progress: score per week per part, predicted retention, calibration, weak points |
| `docs/design/screens/plan.html` | Plan: roadmap of 14 days, time details, the deadline warning |
| `docs/design/screens/corpus.html` | Corpus: sources with origins and an open unit tree |
| `docs/design/screens/paths.html` | Path setup: paths with goals and units, the active path, deadline, time target per weekday, voice |
| `docs/design/screens/plugins.html` | Plugin confirmation (route `#/paths/plugins`): each plugin that waits for a confirmation, with its server parts, its license, the check report, and the buttons "Confirm" and "Reject" |
| `docs/design/APPROVAL.md` | The approval of the learner (§3.3) |

Each screen is one HTML file that works at all widths from 360 to 1440 CSS pixels: one column below 600 pixels, the phone navigation below 600 pixels, the computer navigation from 600 pixels.
Each screen uses example text of the Spanish fixture corpus (Don Quijote), so the mockups show real Spanish text with accents.
Each mockup is static: HTML and CSS only, no script, no network: no web fonts or images from other hosts.
A wide block (table, code, formula) is in a box with `overflow-x: auto`; the page does not scroll sideways.
Each interactive element has a box of at least 44 × 44 CSS pixels and an accessible name.

### 3.2 Tokens

`tokens.css` defines at least these custom properties. S01B copies the file to `organon/web/static/css/tokens.css` and uses only these names.

| Token | Use |
|---|---|
| `--color-bg`, `--color-surface`, `--color-text`, `--color-muted`, `--color-accent`, `--color-ok`, `--color-wrong`, `--color-partial`, `--color-warning`, `--color-border` | Colors. Text on `--color-bg` and on `--color-surface` has a contrast of 4.5 or more |
| `--font-body`, `--font-mono` | Font stacks of system fonts only |
| `--text-sm`, `--text-md`, `--text-lg`, `--text-xl` | Type sizes; `--text-md` is at least 16px |
| `--space-1` to `--space-6` | Spacing scale |
| `--radius` | Corner radius |
| `--touch-min` | `44px` |
| `--nav-height-phone` | Height of the phone navigation bar |
| `--content-max` | Maximum width of the reading column on the computer |

### 3.3 Approval record

`docs/design/APPROVAL.md` has these lines, in this order:

```text
Approved: <YYYY-MM-DD>
Approver: learner
Design commit: <the commit sha of the approved files>
Files: <comma-separated list of the files of §3.1>
Decision 0019: kept | changed (one line with the reason when changed)
```

Only the learner writes this file, or the supervisor at the explicit request of the learner. An agent does not approve its own design.

### 3.4 Must not change

Everything outside `docs/design/`. The design step writes no application code.

## 4. Frameworks and libraries

None. HTML and CSS only. The VALs use the verification kit of F0 (Playwright 1.65.3, axe-core 4.14.1).

## 5. Files to create

```text
docs/design/
  design-system.html
  tokens.css
  screens/today.html  read.html  listen.html  review.html  recall.html  item.html
  screens/practice.html  progress.html  plan.html  corpus.html  paths.html  plugins.html
  APPROVAL.md
```

## 6. Tests to write first

No code tests. The VALs below are the tests of the design. The designer runs them before the PR asks for the approval.

## 7. VALs

Setup: the D0/F0 setup of [protocol §3](../verification-protocol.md#3-setup-from-a-clean-clone), on the design branch.

```gherkin
Scenario: VAL_DEV_D0_1 Each design file exists
  # covers: none (prepares SYS_STUDY_PhoneLayout)
  Given a clean clone of the design branch
  When the verifier lists docs/design
  Then each file of the step file exists
```

```bash
run_val.sh VAL_DEV_D0_1 -- "for f in design-system.html tokens.css APPROVAL.md screens/today.html screens/read.html screens/listen.html screens/review.html screens/recall.html screens/item.html screens/practice.html screens/progress.html screens/plan.html screens/corpus.html screens/paths.html screens/plugins.html; do test -s docs/design/\$f || { echo missing \$f; exit 1; }; done"
```

Pass condition: exit 0.

```gherkin
Scenario: VAL_DEV_D0_2 The tokens file defines each required token
  # covers: none (prepares SYS_STUDY_PhoneLayout)
  Given docs/design/tokens.css
  When the verifier searches each token name
  Then each token is defined and the touch size is 44px
```

```bash
run_val.sh VAL_DEV_D0_2 -- "for t in --color-bg --color-surface --color-text --color-muted --color-accent --color-ok --color-wrong --color-partial --color-warning --color-border --font-body --font-mono --text-sm --text-md --text-lg --text-xl --space-1 --space-2 --space-3 --space-4 --space-5 --space-6 --radius --touch-min --nav-height-phone --content-max; do grep -q -- \"\$t:\" docs/design/tokens.css || { echo missing \$t; exit 1; }; done; grep -Eq -- '--touch-min:[[:space:]]*44px' docs/design/tokens.css"
```

Pass condition: exit 0.

```gherkin
Scenario: VAL_DEV_D0_3 Each screen fits 360 pixels, has large touch targets, passes axe and loads nothing from other hosts
  # covers: none (prepares SYS_STUDY_PhoneLayout, SYS_STUDY_WideBlocks)
  Given the mockups
  When the verifier opens each one at the four profiles
  Then each check passes and a screenshot exists per screen and profile
```

```bash
for s in today read listen review recall item practice progress plan corpus paths plugins; do
  run_val.sh VAL_DEV_D0_3.$s -- "browse.py --val VAL_DEV_D0_3 --do goto:file://$PWD/docs/design/screens/$s.html --do check:fits-width --do check:touch-targets --do check:axe --do check:no-external --do check:console-clean --do shot:$s"
done
run_val.sh VAL_DEV_D0_3.count -- "test \$(ls \$EVIDENCE/VAL_DEV_D0_3/*.png | wc -l) -eq 48"
```

Pass condition: each of the 13 commands exits 0. For `file://` pages, `check:no-external` fails on any request that is not `file://`.

```gherkin
Scenario: VAL_DEV_D0_4 The design-system page shows each component and uses the tokens
  # covers: none (prepares SYS_STUDY_PhoneLayout)
  Given docs/design/design-system.html
  When the verifier opens it at the four profiles
  Then each named component is on the page, the page loads tokens.css, and the checks pass
```

```bash
run_val.sh VAL_DEV_D0_4.1 -- "grep -q 'tokens.css' docs/design/design-system.html && for s in docs/design/screens/*.html; do grep -q 'tokens.css' \$s || { echo \$s; exit 1; }; done"
run_val.sh VAL_DEV_D0_4.2 -- "browse.py --val VAL_DEV_D0_4 --do goto:file://$PWD/docs/design/design-system.html --do expect-visible:[data-component=card] --do expect-visible:[data-component=button] --do expect-visible:[data-component=item-frame] --do expect-visible:[data-component=feedback] --do expect-visible:[data-component=rating] --do expect-visible:[data-component=chart] --do expect-visible:[data-component=nav-phone] --do expect-visible:[data-component=nav-computer] --do expect-visible:[data-component=empty-state] --do expect-visible:[data-component=warning] --do 'eval:getComputedStyle(document.documentElement).getPropertyValue(\"--touch-min\").trim()=\"44px\"' --do check:fits-width --do check:axe --do check:no-external --do shot:design-system"
```

Pass condition: each command exits 0. A component that the design shows only at one width (for example `nav-phone`) is still present in the DOM at every width; `expect-visible` uses the part of the page that shows it at that width, so the design-system page shows both navigation samples at every width.

```gherkin
Scenario: VAL_DEV_D0_5 Wide blocks scroll in their own box on the phone
  # covers: none (prepares SYS_STUDY_WideBlocks)
  Given the read screen with a wide table and a code block
  When the verifier opens it at 360 pixels
  Then the page fits and the wide block can scroll sideways
```

```bash
run_val.sh VAL_DEV_D0_5 -- "browse.py --val VAL_DEV_D0_5 --profiles phone360 --do goto:file://$PWD/docs/design/screens/read.html --do check:fits-width --do 'eval:[...document.querySelectorAll(\"table, pre\")].some(e => { const b = e.closest(\"[style*=overflow], .wide, .scroll-x\") || e.parentElement; return b.scrollWidth > b.clientWidth && getComputedStyle(b).overflowX === \"auto\"; })=true'"
```

Pass condition: exit 0.

```gherkin
Scenario: VAL_DEV_D0_6 The learner approved the design
  # covers: none (gate for every UI step)
  Given docs/design/APPROVAL.md
  When the verifier reads it
  Then it has an approval date, the approver "learner" and a design commit that exists
```

```bash
run_val.sh VAL_DEV_D0_6 -- "grep -Eq '^Approved: [0-9]{4}-[0-9]{2}-[0-9]{2}$' docs/design/APPROVAL.md && grep -q '^Approver: learner$' docs/design/APPROVAL.md && git cat-file -e \$(sed -n 's/^Design commit: //p' docs/design/APPROVAL.md)^{commit}"
```

Pass condition: exit 0. Without this file the step fails, and no UI step (S01B and every step after it with a browser part) can start.

## 8. Out of scope

- Application code, the app shell (S01B) and the section modules (later steps).
- Screens not in the slice 0 list (Watch, Write, History, Source link). Their steps reuse the components of the design system.
- A change of decision 0019. The design may propose one; the approval record states it, and the supervisor updates the decision before S01B starts.
