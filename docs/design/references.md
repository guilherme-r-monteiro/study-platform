# Design references

Status: proposal for review. Date: 2026-12-06.

These references set the direction of the [design system](design-system.md): tidy, clean and calm, with generous spacing, a restrained palette, a strong type hierarchy and short motion.
Each entry gives the source pages, what we observed there, and what Organon takes from it.
Notes come from the pages on the date above. A value marked "not confirmed" was not on a fetched page.

## Summary

| Reference | What Organon takes |
|---|---|
| Linear | Neutral, low-chroma chrome; sidebar and header that frame the content |
| Things 3 | A calm "sheet of paper" look; items that unfold in place so the learner keeps the place |
| Arc | A sidebar that can step back for focus; color per space, used in Organon as one hue per section family |
| Raycast | Keyboard first on the computer; one action menu (open question: Ctrl K palette) |
| Duolingo | Short feedback after each answer; larger motion only for milestones |
| Readwise Reader | Reading, source links and audio speed on one surface |
| Apple Human Interface Guidelines | 44 px touch targets; contrast in both themes; under reduced motion, fades replace movement |
| Material 3 motion | The easing curves and the duration steps of the motion tokens |
| Radix Colors and Themes | A role for each step: backgrounds, borders, solid, text |
| shadcn/ui | Token pairs (background and foreground); one radius scale |
| Vercel Geist | Default, hover and active states for backgrounds and borders; two text levels for most text |
| Anki | Show answer, then four ratings, each with its next interval and a key |

## Linear

- Page: https://linear.app/now/how-we-redesigned-the-linear-ui
- The themes come from three inputs (base color, accent color, contrast) in the LCH color space. Before, each theme had 98 variables.
- The team made the blue accent less strong, so that the interface is more neutral.
- The sidebar and the header make an "inverted L" around the content. Labels, icons and buttons align on the same axes.
- **Take:** a neutral chrome. The sidebar of Organon is light and quiet; the content is the focus. A small hue on each section family replaces the one blue accent.

## Things 3

- Page: https://culturedcode.com/things/
- Reviewers on the page call it "a sheet of clean paper" with "lovely, unfolding animations" that "keep your place".
- It won the Apple Design Award twice.
- **Take:** white cards on a light gray page, few lines, and motion that keeps the place (cards and feedback open where they are).

## Arc

- Page: https://arc.net/ (the page now presents Dia, which keeps the Arc model)
- A vertical sidebar that a key hides for focus.
- Each profile has its own color tint, from faint to strong.
- **Take:** the sidebar stays quiet. Each section family has its own hue, as each Arc space has its own color.

## Raycast

- Page: https://www.raycast.com/
- "Keyboard First" and "Think in milliseconds". One list, one selected item, one action panel.
- **Take:** keyboard keys on the review ratings (1 to 4, Space). A Ctrl K palette is an open question.

## Duolingo

- Pages: https://blog.duolingo.com/building-character/ and https://blog.duolingo.com/streak-milestone-design-animation
- A short animation follows each correct answer. Larger celebrations come at milestones (1 week, 1 month, 100 days).
- The team treats timing as important as the design itself.
- Durations and easing values are not published (not confirmed).
- **Take:** answer feedback is short (300 ms pop-in, a 400 ms shake for a wrong choice). No sounds and no characters: the platform is for adults and for long sessions.

## Readwise Reader

- Page: https://readwise.io/read
- Highlights, notes and tags on text, images and tables. Reads documents aloud with adjustable speed. Works from the keyboard only. Has a distraction-free view.
- **Take:** the Read screen is one reading column with page locators, the unit card and the source links next to it, and Listen on the same unit.

## Apple Human Interface Guidelines

- Pages: https://developer.apple.com/design/human-interface-guidelines/accessibility, https://developer.apple.com/design/human-interface-guidelines/typography, https://developer.apple.com/design/human-interface-guidelines/color, https://developer.apple.com/design/human-interface-guidelines/motion
- Touch targets on iOS: 44 × 44 pt by default, 28 × 28 pt minimum.
- Reduce Motion: reduce automatic and repeated animations, zoom, scale and peripheral motion. Replace x, y and z movement with fades. Do not animate depth.
- Motion is optional and never the only way to give information. Feedback motion is brief and precise.
- Contrast: 4.5:1 for text up to 17 pt; 3:1 for large or bold text. Check both themes.
- Use color with restraint and one meaning per color. Do not use color alone.
- **Take:** `--touch: 44px`; contrast checked for each token pair in both themes; a `prefers-reduced-motion` block that changes movement to fades and stops loops; status always with an icon and words.

## Material 3 motion

- Pages: https://m3.material.io/styles/motion/easing-and-duration/tokens-specs and the token file https://github.com/material-components/material-web/blob/main/tokens/versions/v0_192/_md-sys-motion.scss
- Easing: standard `cubic-bezier(0.2, 0, 0, 1)`; emphasized decelerate `cubic-bezier(0.05, 0.7, 0.1, 1)`; emphasized accelerate `cubic-bezier(0.3, 0, 0.8, 0.15)`.
- Durations: short 50 to 200 ms, medium 250 to 400 ms, long 450 to 600 ms, extra long 700 to 1000 ms.
- **Take:** `--ease-standard`, `--ease-enter` and `--ease-exit` use these three curves. `--dur-instant` (100), `--dur-short` (200), `--dur-medium` (300), `--dur-long` (500) and `--dur-chart` (700) use the steps of the scale.

## Radix Colors and Radix Themes

- Pages: https://www.radix-ui.com/colors/docs/palette-composition/understanding-the-scale and https://www.radix-ui.com/themes/docs/theme/overview
- A 12-step scale: 1 app background; 2 subtle background; 3 to 5 component backgrounds (normal, hover, selected); 6 subtle border; 7 border of interactive elements; 8 strong border and focus ring; 9 and 10 solid and its hover; 11 low-contrast text; 12 high-contrast text.
- **Take:** each Organon token has one role of this kind: `--bg` (1), `--surface-2` (2 to 3), `--line` (6), `--line-strong` (7, at 3:1 for inputs), `--brand` (9), `--brand-hover` (10), `--text-2` (11), `--text` (12).

## shadcn/ui

- Page: https://ui.shadcn.com/docs/theming
- Tokens come in pairs, such as `primary` and `primary-foreground`. Dark mode sets the same tokens again. One radius variable (10 px by default) and five chart colors.
- **Take:** `--brand` with `--brand-ink`, `--highlight` with `--highlight-ink`; the dark theme sets the same names; three radius steps (8, 12, 16 px); three series colors for charts.

## Vercel Geist

- Page: https://vercel.com/geist/colors
- Backgrounds and borders have default, hover and active steps. Two text levels carry most text.
- **Take:** most text is `--text` or `--text-2`; `--text-3` is only for labels and axis text.

## Anki

- Page: https://docs.ankiweb.net/studying.html
- The front shows first; Show Answer (Space) shows the back. Four buttons: Again (1), Hard (2), Good (3), Easy (4). Each button shows the next interval.
- **Take:** the Review cards screen uses the same order, keys and interval hints.
