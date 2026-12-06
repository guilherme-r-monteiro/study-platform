# Organon design system

Status: proposal for review. Date: 2026-12-06.

The design system is one file: [design-system.css](design-system.css). Each mockup uses only this file and plain HTML.
The page [components.html](components.html) shows every token and component in the light and the dark theme.
The direction comes from the [design references](references.md).

## 1. Principles

- **Calm.** Light gray page, white cards, one accent. The content is the focus, not the chrome.
- **One column on the phone.** Each page fits 360 CSS pixels. Below 600 pixels the layout is one column. Wide blocks scroll sideways in their own box (`SYS_STUDY_PhoneLayout`, `SYS_STUDY_WideBlocks`).
- **One main action per screen.** A primary button, or a clear next step.
- **Status with words and icons.** Color never carries a meaning alone.
- **Short motion.** Motion shows a change of state. Under reduced motion, fades replace movement.

## 2. Tokens

### Color

Each token has one role. The dark theme sets the same names again. The theme follows the system setting; `data-theme="light"` or `data-theme="dark"` on an element forces a theme.

| Token | Role |
|---|---|
| `--bg`, `--surface`, `--surface-2` | Page, cards, quiet fills (inputs of a group, tracks, table heads) |
| `--line`, `--line-strong` | Divider lines; borders of controls (3:1 on the surface) |
| `--text`, `--text-2`, `--text-3` | Main text; secondary text; labels and axis text |
| `--brand`, `--brand-hover`, `--brand-ink` | Primary button and its text |
| `--accent`, `--accent-soft` | Links, current state, selected fills |
| `--nav-*` | Sidebar and current section |
| `--bar-bg` | Translucent top bar and tab bar on the phone |
| `--player-*` | The dark playback bar |
| `--ok`, `--warn`, `--bad` and their `-soft` fills | Status: correct, attention, wrong. Not used for chart series |
| `--highlight`, `--highlight-ink` | Current sentence in a narration; the key part of a prompt |
| `--series-1` to `--series-3` | Chart series, in this fixed order |
| `--target-band`, `--target-line` | The time target behind the charts |

Contrast, checked for each pair in both themes: text tokens on `--bg`, `--surface` and `--surface-2` are 4.5:1 or more; status text on its soft fill is 4.5:1 or more; `--line-strong` and `--series-1` on the surface are 3:1 or more.

### Type

| Token | Size | Use |
|---|---|---|
| `--fs-3xl` | 36 px | Recorder time |
| `--fs-2xl` | 28 px | Page title, tile values |
| `--fs-xl` | 22 px | Prompt of an item, reading headings |
| `--fs-lg` | 18 px | Section title, large buttons, reading text |
| `--fs-md` | 16 px | Body text and inputs (16 px stops the zoom of phone browsers on input) |
| `--fs-sm` | 14 px | Secondary text |
| `--fs-xs` | 12 px | Labels, chips, axis text |

The interface uses the system sans serif. Long text (Read, Listen) uses a serif at 18 px with a line height of 1.7 and a width of 42 em or less. Code uses the system monospace.

### Space, radius and size

- Space steps: 4, 8, 12, 16, 24, 32, 48 px (`--s-1` to `--s-7`).
- Radius: 8 px (controls), 12 px (cards), 16 px (sheets and the playback bar on the phone).
- Touch target: 44 px or more (`--touch`).
- Sidebar 232 px; tab bar 60 px; content width 1120 px or less.

### Motion

| Token | Value | Use |
|---|---|---|
| `--dur-instant` | 100 ms | Press feedback |
| `--dur-short` | 200 ms | Hover, color changes, leaving elements |
| `--dur-medium` | 300 ms | Answer feedback, entering elements |
| `--dur-long` | 500 ms | Card flip, page entry |
| `--dur-chart` | 700 ms | Fills of bars and charts |
| `--ease-standard` | `cubic-bezier(0.2, 0, 0, 1)` | State changes |
| `--ease-enter` | `cubic-bezier(0.05, 0.7, 0.1, 1)` | Elements that arrive |
| `--ease-exit` | `cubic-bezier(0.3, 0, 0.8, 0.15)` | Elements that leave |
| `--stagger` | 40 ms | Delay between the blocks of a page as they enter |

The curves and steps come from Material 3 motion.

## 3. Motion patterns

All motion is CSS. No pattern needs a script.

| Pattern | How |
|---|---|
| Navigation between sections | Cross-document view transitions (`@view-transition`): the page fades out and the new page rises in; the sidebar, the tab bar and the playback bar stay in place. Browsers without support change the page at once |
| Page entry | `.enter`: the blocks of the page rise in one after the other |
| Card flip | `.flip`: a checkbox turns the card in 3D; the rating buttons pop in after the turn |
| Answer feedback | `.quiz`: the chosen answer turns green or red; a wrong choice shakes once; the feedback block pops in |
| Progress fills | `.bar`, chart bars, roadmap days and chart lines grow or draw on entry |
| Recorder | The stop button pulses; the level bars move; the state dot blinks |
| Current item of a session | The current segment of the session progress glows |

Under `prefers-reduced-motion: reduce`: rise and pop become fades; the card flip becomes a fade; loops, fills, draws and the shake stop; press scaling stops.

## 4. Components

| Component | Classes | Notes |
|---|---|---|
| App shell | `.shell`, `.sidebar`, `.nav-link`, `.topbar`, `.tabbar` | Sidebar from 600 px; top bar and a five-tab bar below 600 px |
| Page head | `.page-head`, `.eyebrow` | Title, one line of context, one main action |
| Card and tile | `.card`, `.card-head`, `.card-body`, `.card-foot`, `.tile` | |
| Buttons | `.btn`, `.btn-primary`, `.btn-quiet`, `.btn-danger`, `.btn-lg`, `.btn-block`, `.btn-icon` | 44 px high or more |
| Inputs | `.field`, `.label`, `.hint`, `.input`, `.textarea`, `.select`, `.seg`, `.check` | `.input-ok` and `.input-bad` for typed answers |
| Chips and notices | `.chip-*`, `.notice-info`, `.notice-ok`, `.notice-warn`, `.notice-bad` | A notice always has an icon and words |
| Lists | `.list`, `.step-dot` | Rows of 56 px or more |
| Item card | `.item-card`, `.item-meta`, `.prompt`, `.feedback-ok`, `.feedback-bad`, `.cite`, `.flag` | Every item has a flag control and source links |
| Review | `.flip`, `.rating`, `.session-progress`, `.kbd` | Again, Hard, Good, Easy with the next interval and the key |
| Choices | `.quiz`, `.choices`, `.choice` | Feedback after the answer, with the correct answer and the source |
| Confidence | `.confidence` | Sure and Not sure |
| Reader | `.reader`, `.passage`, `.passage-now`, `.locator`, `.wide`, `.table` | Locators link to the page of the source |
| Playback bar | `.player`, `.player-seek`, `.player-btn`, `.player-play` | Fixed above the tab bar on the phone, at the bottom on the computer; −15 s, play, +15 s, speed |
| Recorder | `.recorder`, `.rec-button`, `.rec-time`, `.rec-state`, `.rec-level` | |
| Attempts | `.compare`, `.attempt`, `.idea-hit` | Earlier inputs side by side |
| Rubric | `.rubric`, `.criterion`, `.levels` | One row of levels per criterion |
| Plugin frame | `.frame`, `.frame-head`, `.frame-body`, `.frame-foot` | The head names the plugin and shows "sandboxed"; the host owns the foot with Submit; the body scrolls sideways when the plugin is wider |
| Code | `.code`, `.ln`, `.tk-*`, `.tests` | Line numbers; colors for the highlight in both themes |
| Charts | `.chart`, `.legend`, `.target-band`, `.target-line`, `.s1` to `.s3` | Inline SVG; direct labels; a legend for two or more series; one axis only |
| Roadmap | `.roadmap`, `.day`, `.day-stack` | 14 days; stacked minutes per kind of task over the target band |
| Unit tree | `.tree` | Native `details` and `summary` |

## 5. Use in slice 1

Slice 1 copies `design-system.css` into the web interface as the token and component layer. Each section module uses these classes. A new component goes into this file and into `components.html` first.
