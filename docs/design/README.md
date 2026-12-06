# Screen design (slice 0)

Status: approved by the learner on 2026-12-06, see [APPROVAL.md](APPROVAL.md).

This folder holds the screen design step of the [implementation slices](../architecture/implementation-slices.md): mockups of the main screens of the [concept of operations](../concept/concept-of-operations.md) for the phone and the computer, and a small design system.
The product name is **Organon**.
The learner approves the mockups and the design system before slice 1 builds the app shell.

| File | What it is |
|---|---|
| [index.html](index.html) | Review page: each screen live at phone width and computer width, side by side |
| [tokens.css](tokens.css) | The tokens as custom properties on `:root`, light and dark |
| [design-system.css](design-system.css) | The components and the motion; it reads the tokens |
| [design-system.md](design-system.md) | Short guide to the tokens, the components and the motion |
| [design-system.html](design-system.html) | Every token and component in both themes, each component with a `data-component` attribute |
| [APPROVAL.md](APPROVAL.md) | The approval record of the learner |
| [references.md](references.md) | Design references and what Organon takes from each |
| `screens/*.html` | One static mockup per screen |
| Figma file | Variables, text styles, components and five screens, built from `tokens.css` and `design-system.css`: https://www.figma.com/design/kPz0QbKdpkBjMwvrdVPqnc |

Open `index.html` in a browser. The mockups need no server and no build step, in line with [decision 0019](../decisions/0019-web-stack.md).
Each mockup uses only `tokens.css`, `design-system.css` and plain HTML. The card flip, the answer feedback, the checkboxes and the rubric work with CSS only.
The example subject is Spanish. The practice screens use an electronics path (tool frame) and a programming path (code exercise), as journey J9 does.

## Screens

```mermaid
flowchart TB
    shell[App shell: sidebar or tab bar] --> today[Today]
    today --> review[Review cards and exercise feedback]
    today --> read[Read with source links]
    today --> listen[Listen with narration]
    today --> recall[Recall: record, write, history]
    today --> practice[Practice: tool frame, code exercise, rubric]
    shell --> progress[Progress]
    shell --> plan[Plan and roadmap]
    shell --> setup[Path setup and Sources]
```

Each screen traces to its section in the [section map](../concept/concept-of-operations.md#2-section-map) and to the [journey steps](../concept/concept-of-operations.md#4-journeys).

| Screen | Sections | Journey steps | What it shows |
|---|---|---|---|
| [App shell and all sections](screens/shell.html) | Section map (§2) | J2.1 | Sidebar on the computer; bottom tab bar and More list on the phone. |
| [Today](screens/today.html) | Today | J2.2, J3.1, J9.1 | The prepared session as ordered tasks, with one main action. |
| [Review cards and exercise feedback](screens/review.html) | Review cards, Exercises, Tests | J2.3, J2.4, J2.7, J4.4, J4.5, J4.7 | Turn the card, rate it; pick an answer to see the feedback and the source link. |
| [Read with source links](screens/read.html) | Read, Source link | J2.6, J4.6 | Reading column with page locators, a wide table that scrolls sideways, the unit card and its sources. |
| [Listen with narration](screens/listen.html) | Listen | J2.6 | Narration text with the current sentence marked, and the fixed playback bar. |
| [Recall: record, write, history](screens/recall.html) | Record recall, Write, History | J3.1 to J3.9 | Recorder, idea units to mark, written summary, earlier attempts side by side, weak points. |
| [Practice item with a tool frame](screens/item-tool.html) | Practice, Tests | J4.3, J4.5 (tool item) | Circuit board placeholder in a sandboxed frame, confidence, and check results. |
| [Code exercise and rubric](screens/practice.html) | Practice | J9.1 to J9.7 | Editor, visible tests and the hidden count, then a photo with a rubric self-grade. |
| [Progress](screens/progress.html) | Progress | J3.9, J4.8, J5.7, J6.4 | Daily time with the target as a band in the background, score per part, calibration, weak points. |
| [Plan and roadmap](screens/plan.html) | Plan | J5.6, J5.7, J6.3 | 14-day roadmap against the target band, the day list, time details and the deadline warning state. |
| [Path setup](screens/paths.html) | Path setup | J1.13, J6.6 | Paths with the active one, units in order, and deadline, time target and voice settings. |
| [Item in a frame](screens/item.html) | Exercises, Tests | J4.3, J4.5 | A choice item with the confidence control, the feedback with the correct answer and the source link, and the flag. |
| [Plugin confirmation](screens/plugins.html) | Path setup | J1.13 | Each plugin that waits, with its server parts, license, check report, and the buttons Confirm and Reject. |
| [Sources](screens/corpus.html) | Corpus | J1.13, J8.9 | Unit tree of a source with sizes and page ranges, the list of sources, and the origin record. |

Sections without a mockup of their own: Watch uses the playback bar of Listen with the video above it; Debate uses the Write box; History is in the Recall screen (attempts side by side) and the Progress screen (weak points); Tests use the item card of the Review screen with the confidence control of the tool item.

## How the screens meet the layout requirements

| Rule | In the mockups |
|---|---|
| Fits 360 CSS pixels; one column below 600 pixels (`SYS_STUDY_PhoneLayout`) | Shell and every screen; checked at 390 and 360 pixels |
| Wide blocks scroll in their own box (`SYS_STUDY_WideBlocks`) | The table of endings in Read, the roadmap in Plan, the plugin frame and the code editor |
| Touch targets of 44 pixels or more | `--touch` on buttons, tabs, inputs, choices and rubric levels |
| Contrast | 4.5:1 for text and 3:1 for control borders and chart marks, in both themes |
| Reduced motion | Fades replace movement; loops stop |

## Kept from the current interface

The current interface (`pscpp/web/static/`) has parts that work. The design keeps them:

- the fixed playback bar with −15 s, play, +15 s and speed, above the tab bar on the phone;
- the reader with a narrow column, large text and links to the passage;
- the recorder with a blinking state dot and a large stop button;
- the review card with four ratings and the back side with the source;
- the dark playback bar, now in warm ink instead of navy.

## Open design questions for the learner

1. Phone tab bar: Today, Study, Practice, Progress, More. Is this the right set of five?
2. Hues: study blue-violet, practice teal, progress plum, setup clay, on warm neutral surfaces. Keep these four?
3. Reading type: a serif for long text (Read, Listen) and a sans serif for the interface. Keep the serif?
4. Theme: follow the system setting only, or also add a switch in Path setup?
5. Card review: show the next interval on each rating button, as in Anki?
6. Motion: is the amount right (page entry, card flip, feedback, fills, recorder pulse), or do you want less?
7. Keyboard: add a Ctrl K palette on the computer to go to a unit, a source or a section?
8. Decision 0019: the mockups need no framework and no build step. The design step finds no reason to change the decision.
