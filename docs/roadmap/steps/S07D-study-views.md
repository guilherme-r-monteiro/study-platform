# S07D: Today, Read, Review cards and the item view

Wave 8. Model class: strong model (start time budget and the session flow in the browser). Size: L. Slice: 7.

## 1. Goal

Let the learner study a prepared session in the browser of the computer and of the phone, with no agent: the first item shows in 2 seconds or less, each review asks for the recall before it shows the answer, each answer gets its grade, the correct answer, the feedback and the source link at once.
Add the Read section, which shows the text of a unit with its passages, locators and source origin.

- System requirements delivered: `SYS_STUDY_CardSection`, `SYS_STUDY_RecallFirst`, `SYS_STUDY_SessionStart`, `SYS_STUDY_ReadSection`, `SYS_STUDY_PhoneLayout` (the study pages), `SYS_STUDY_WideBlocks` (in items and answers), `SYS_STUDY_StudyOffline`, `SYS_STUDY_AnswerFeedback` (view), `SYS_STUDY_GraderFeedback`, `SYS_STUDY_ExercisesAndTests` (view).
- Acceptance scenarios moved forward: `VAL_STUDY_SpacedReview` (passes end to end after this step), `VAL_STUDY_PhoneSession` (read and review parts; listen in S08C, watch in S04B).

## 2. Depends on

| Step | What it gives |
|---|---|
| S07B | `get_today`, `get_session`, `get_answer`, `submit_input`, prepared sessions, `_test/prebuild` |
| S07C | `renderMarkdown`, wide blocks |
| S02C | `frame-host.js`: `mountFrame`, `FrameHandle`; the plugin file route with its content security policy |
| S02E (through S07B) | The views of `flashcard@1`, `choice@1`, `typed-answer@1` in frames |
| S06C (through S06B) | The source link view `#/source/<item_id>` |
| S01B | The shell, the device kind (`phone` or `computer`), routes, tokens |

## 3. Architecture slice

Components: `CMP_StudyViews`, `CMP_WebShell` (device kind, used), `CMP_FrameHost` (used), `CMP_RenderPipeline` (used).
Read first: [web-interface.md §2, §4, §5](../../architecture/web-interface.md), [learning-engine.md §5 "In the session"](../../architecture/learning-engine.md), the mockups Today, Read, Review cards and the item view of `docs/design/` (D0), README [§8.1](../README.md#81-interface-ledger).

```mermaid
flowchart TB
    open[Open Today] --> today[get_today with the device kind]
    today --> frame[Item view: frame of the item type, data-ready when the frame sends ready]
    frame --> kind{Self-rated type?}
    kind -->|yes| show[Show answer button; answer hidden]
    show --> answer[get_answer: answer and source link]
    answer --> rate[Again, Hard, Good, Easy]
    kind -->|no| submitf[The frame sends submit with the input]
    rate --> submit[submit_input]
    submitf --> submit
    submit --> feedback[Feedback: grade, correct answer, grader feedback, source link, requeue note]
    feedback --> next[Next: next_item or session done]
```

### 3.1 Item view module `organon/web/static/js/item-view.js`

```text
export async function showItem(container, sessionItem, { subjectId, sessionId, onDone }): Promise<void>
```

| Part | Rule | `data-testid` | Requirement |
|---|---|---|---|
| Progress | "n of m" from the session list | `session-progress` | |
| Frame | `mountFrame(container, {src: view_url, contract: "item-type@1", init: {body, locale, theme}})`. When the frame sends `ready`, the frame element gets `data-ready="true"`. The frame of the next item is mounted hidden while the learner works on the current item | `item-frame` | `SYS_STUDY_SessionStart` |
| Recall first | For a self-rated item the answer panel and the rating buttons are not in the page until the learner taps "Show answer" | `show-answer` | `SYS_STUDY_RecallFirst` |
| Answer | After "Show answer": `get_answer`, then the answer rendered with `renderMarkdown` in a panel, and `FrameHandle.showFeedback` with the same answer | `answer` | `SYS_STUDY_RecallFirst` |
| Rating | Four buttons "Again" (1), "Hard" (2), "Good" (3), "Easy" (4), each at least 44 × 44 CSS pixels, in one row of equal width below 600 pixels | `rate-1` … `rate-4` | `SYS_STUDY_CardSection` |
| Graded submit | The `submit` message of the frame gives the content of `submit_input` | | `SYS_STUDY_ExercisesAndTests` |
| Feedback | After `submit_input`: the rating as text, the correct answer rendered, the grade feedback rendered (only when not empty), a link "Source" to `#/source/<item_id>`, and the note "This item comes back later in this session." when `requeued` is true; `FrameHandle.showFeedback` with the same data | `feedback`, `grade-score` (the score in percent), `correct-answer`, `grader-feedback`, `source-link`, `requeued` | `SYS_STUDY_AnswerFeedback`, `SYS_STUDY_GraderFeedback` |
| Next | A button "Next" that shows `next_item`; at the end the text "Session done" | `next`, `session-done` | |
| Timing | `started_at` is the time the item became visible; `seconds` is the time to the submit | | `SYS_STUDY_InputRecord` |

The text of the correct answer: `answer.back` when it is a string; else the texts of `answer.accepted`; else the option texts of `body.options` at the indexes of `answer.correct`; else the answer as formatted JSON in a code block.

### 3.2 Sections

| Section | Route | Module | Content | Requirement |
|---|---|---|---|---|
| Today | `#/today` | `sections/today.js` | `get_today` with the device kind of the shell, then `showItem` for each item in order. The first call happens when the module loads, before other requests of the section. A "Read unit" link (`read-unit`) for each new unit of the session | `SYS_STUDY_SessionStart`, `SYS_STUDY_StudyOffline` |
| Review cards | `#/review` | `sections/review.js` | The same session, only the items with `self_rated` true, one at a time with the same item view | `SYS_STUDY_CardSection` |
| Read | `#/read/<unit_id>` | `sections/read.js` | `get_unit` with `format: "passages"`: the title (`read-title`), the path of titles, each passage rendered (`passage`, attribute `data-passage-id`) with its locator label (`passage-locator`: "p. 12" or "p. 12–13" for documents, "lines 10–14" for text, "01:20–02:05" for media), the figures with captions, the source origin (`read-origin`: title, type, URL or file path, date), and for a PDF source a link "Open the source at this page" (`open-source`) to `/media/<subject_id>/raw/<sha256>.pdf#page=<n>` | `SYS_STUDY_ReadSection` |
| Item | `#/item/<item_id>` and `#/item/<item_id>?context=test` | `sections/item.js` | `open_item` with the context from the query (`test` or `practice`; default `practice`) and the device kind, then `showItem` for the one item, with the same item view, feedback and source link as Today. Later steps add controls to this view (S09C confidence and flag, S13C file inputs, S14B to S14E) | `SYS_STUDY_ExercisesAndTests`, `SYS_STUDY_AnswerFeedback` |

Layout: one column below 600 pixels; each page fits 360 CSS pixels; wide blocks scroll in their box (S07C); touch targets at least 44 × 44 CSS pixels.
Speed: the shell loads only the module of the open section; the item frame of the first item mounts before any other request of the section; responses are compressed (`GZipMiddleware` of FastAPI, minimum size 500 bytes, added in this step to `organon/api/app.py`). The shell does not load the vendor scripts or their CSS: `renderMarkdown` of `render.js` loads markdown-it at the first render, highlight.js with its CSS when the Markdown has a code fence, and KaTeX with its CSS and auto-render when the Markdown has math. The frame of the next item mounts after the frame of the shown item is ready (decision of 2026-12-09, a change to S01B and S07C).

### 3.3 Must not change

The operations and shapes of S07B, `render.js` (S07C) except the vendor loading of §3.2, `frame-host.js` (S02C), the views of the core item types (S02E), the shell of S01B except the lazy registration of the sections, the preloads and the early `get_active` call of the Today chain and the removal of the vendor scripts, `pscpp/web/`, `tools/verify/`, `tests/fixtures/corpus/`.

## 4. Frameworks and libraries

No new library. FastAPI 0.165.1 `GZipMiddleware`. Tests: Playwright 1.65.3.

## 5. Files to create or change

```text
organon/web/static/js/item-view.js
organon/web/static/js/sections/today.js
organon/web/static/js/sections/review.js
organon/web/static/js/sections/read.js
organon/web/static/js/sections/item.js
organon/web/static/js/lib/answer-text.js
organon/web/static/css/sections/study.css
organon/web/static/js/routes.js           registers today, review, read, item
organon/api/app.py                        GZipMiddleware
tests/e2e/test_today.py
tests/e2e/test_review_cards.py
tests/e2e/test_read.py
tests/e2e/test_item_route.py
tests/e2e/test_start_time.py
tests/unit/web/test_answer_text.py        runs answer-text.js in a headless page
```

## 6. Tests to write first

| Test | Proves |
|---|---|
| `test_answer_text.py::test_cases` | `back`, `accepted`, `correct` with options, and other answers give the texts of §3.1 |
| `test_today.py::test_answer_hidden_until_show_answer` | Before the tap, no `answer` and no `rate-3` in the page; after it, both are visible |
| `test_today.py::test_good_rating_shows_feedback_and_next` | After "Good": `feedback`, `correct-answer` and `source-link` are visible; "Next" shows the second item |
| `test_today.py::test_choice_wrong_shows_grader_feedback` | A wrong option gives `grader-feedback` and the correct option text |
| `test_today.py::test_again_shows_requeue_note` | "Again" on a new card shows `requeued` |
| `test_review_cards.py::test_only_self_rated_items` | With 4 flashcards and 1 choice item in the session, the Review cards section shows 4 items |
| `test_read.py::test_passages_and_locators` | The count of `passage` equals the passages of `get_unit`; each has a locator label |
| `test_start_time.py::test_first_item_ready_under_2_s_throttled` | Chromium, CPU slowdown 4, 1.6 Mbit/s, 150 ms: `data-ready=true` within 2,000 ms of the navigation |

## 7. VALs

Setup: [protocol §3](../verification-protocol.md#3-setup-from-a-clean-clone) with `STEP=S07D`, then:

```bash
serve.sh start
api() { curl -s -X POST -H 'content-type: application/json' -d "$2" "http://127.0.0.1:$ORGANON_PORT/api/v1/$1"; }
sql() { python -c "import sqlite3,sys,json; print(json.dumps(sqlite3.connect(sys.argv[1]).execute(sys.argv[2]).fetchall()))" "$ORGANON_HOME/subjects/$1/subject.sqlite" "$2"; }
export -f api sql
seed() { local n=$1; shift; for s in "$@"; do apiseq.py "$WORK/$s.json" --vars "$EVIDENCE/$n.vars.json" || return 1; done; }
V() { jq -r ".$2" "$EVIDENCE/$1.vars.json"; }
```

`seed <name> <seeds...>` makes a new subject; SEED_PATH makes its path the active path, so the browser shows the last seeded subject. The seeds are the JSON of [protocol §7.3](../verification-protocol.md#73-seeds). No agent process runs: only the server.
The item frames use the `frame:` action of `browse.py` to act inside a frame ([protocol §4.4](../verification-protocol.md#44-browsepy)). The core views of S02E have, inside the frame, one `role=radio` per option of `choice@1` with the option text as its name, and a button "Check".

```gherkin
Scenario: VAL_DEV_S07D_1 The first item shows in 2 seconds or less on a slow phone
  # covers: SYS_STUDY_SessionStart
  # limit: chromium-only
  Given a prepared session and no agent
  When the learner opens Today on a 360-pixel phone and on a Pixel 7 with a slow CPU and a slow network
  Then the frame of the first item is ready within 2000 ms of the navigation
```

```bash
seed s SEED_SUBJECT SEED_CORPUS SEED_PATH SEED_ITEMS SEED_SESSION
run_val.sh VAL_DEV_S07D_1 -- "browse.py --val VAL_DEV_S07D_1 --profiles phone360,pixel7 --do throttle:phone --do goto:/#/today --do 'expect-visible-within:[data-testid=item-frame][data-ready=true]=2000' --do shot:first-item"
```

Pass condition: exit 0 and two screenshots `first-item-phone360.png`, `first-item-pixel7.png`.

```gherkin
Scenario: VAL_DEV_S07D_2 A card review asks for the recall first, then rates, gives feedback and comes back after "Again"
  # covers: SYS_STUDY_CardSection, SYS_STUDY_RecallFirst, SYS_STUDY_AnswerFeedback, SYS_STUDY_StudyOffline, SYS_STUDY_PhoneLayout
  Given a new subject with a prepared session for each device profile and no agent
  When the learner opens Today
  Then the answer and the rating buttons are not shown
  When the learner taps "Show answer"
  Then the answer "En un lugar de la Mancha" shows with the four rating buttons
  When the learner taps "Good"
  Then the feedback shows the correct answer and the source link
  When the learner taps "Next", shows the answer of the second card and taps "Again"
  Then the note says that the card comes back later in the session
  And each page fits the screen, has large touch targets, passes the accessibility check and loads nothing from another host
```

```bash
for prof in desktop phone360 pixel7 iphone14; do
  seed "c-$prof" SEED_SUBJECT SEED_CORPUS SEED_PATH SEED_ITEMS SEED_SESSION
  run_val.sh "VAL_DEV_S07D_2.$prof" -- "browse.py --val VAL_DEV_S07D_2 --profiles $prof --do goto:/#/today --do 'expect-visible:[data-testid=item-frame][data-ready=true]' --do 'expect-hidden:[data-testid=answer]' --do 'expect-hidden:[data-testid=rate-3]' --do check:fits-width --do check:touch-targets --do shot:prompt --do 'tap:[data-testid=show-answer]' --do 'expect-text:[data-testid=answer]=En un lugar de la Mancha' --do 'expect-count:[data-testid^=rate-]=4' --do check:touch-targets --do shot:answer --do 'tap:[data-testid=rate-3]' --do 'expect-text:[data-testid=correct-answer]=En un lugar de la Mancha' --do 'expect-visible:[data-testid=source-link]' --do \"eval:document.querySelector('[data-testid=source-link]').getAttribute('href').startsWith('#/source/')=true\" --do shot:feedback --do 'tap:[data-testid=next]' --do 'tap:[data-testid=show-answer]' --do 'tap:[data-testid=rate-1]' --do 'expect-visible:[data-testid=requeued]' --do check:fits-width --do check:no-external --do check:console-clean --do check:axe --do shot:requeued"
done
```

Pass condition: the four commands exit 0, and `$EVIDENCE/VAL_DEV_S07D_2/` has `prompt-`, `answer-`, `feedback-` and `requeued-` screenshots for each of the four profiles (16 files). `check:console-clean` runs before `check:axe`: axe-core 4.14 posts to the sandboxed item frames with the page origin as the target, and WebKit records each such message as a console error.

```gherkin
Scenario: VAL_DEV_S07D_3 The ratings of the browser are stored with their grades
  # covers: SYS_STUDY_CardSection, SYS_STUDY_StudyOffline
  Given the sessions of VAL_DEV_S07D_2
  When the verifier reads the database of each subject
  Then each has 2 inputs with the self grades 3 and 1, and the second card is still in the queue
```

```bash
for prof in desktop phone360 pixel7 iphone14; do
  S=$(V "c-$prof" subject)
  run_val.sh "VAL_DEV_S07D_3.$prof" -- "sql $S \"select g.rating from input i join grade g on g.input_id = i.id where g.grader = 'self' order by i.started_at\" | jq -e '. == [[3], [1]]'"
done
```

Pass condition: the four commands exit 0.

```gherkin
Scenario: VAL_DEV_S07D_4 A graded exercise shows the grader feedback, the correct answer and the source link
  # covers: SYS_STUDY_ExercisesAndTests, SYS_STUDY_GraderFeedback, SYS_STUDY_AnswerFeedback
  Given a new subject whose session has the choice item third
  When the learner rates the first two cards "Good" and selects the wrong option "Hace mucho tiempo" in the frame and taps "Check"
  Then the feedback shows the grader feedback, the correct option "No hace mucho tiempo" and the source link
```

```bash
for prof in desktop pixel7 iphone14; do
  seed "x-$prof" SEED_SUBJECT SEED_CORPUS SEED_PATH SEED_ITEMS SEED_SESSION
  run_val.sh "VAL_DEV_S07D_4.$prof" -- "browse.py --val VAL_DEV_S07D_4 --profiles $prof --do goto:/#/today --do 'tap:[data-testid=show-answer]' --do 'tap:[data-testid=rate-3]' --do 'tap:[data-testid=next]' --do 'tap:[data-testid=show-answer]' --do 'tap:[data-testid=rate-3]' --do 'tap:[data-testid=next]' --do 'expect-visible:[data-testid=item-frame][data-ready=true]' --do 'frame:[data-testid=item-frame]' --do 'tap:role=radio[name=\"Hace mucho tiempo\"]' --do 'tap:role=button[name=\"Check\"]' --do frame:main --do 'expect-visible:[data-testid=grader-feedback]' --do 'expect-text:[data-testid=correct-answer]=No hace mucho tiempo' --do 'expect-visible:[data-testid=source-link]' --do 'expect-visible:[data-testid=requeued]' --do check:fits-width --do check:axe --do shot:choice-feedback"
done
```

Pass condition: the three commands exit 0 and three screenshots `choice-feedback-<profile>.png` exist.

```gherkin
Scenario: VAL_DEV_S07D_5 A wide answer scrolls in its box and the page keeps the phone width
  # covers: SYS_STUDY_WideBlocks, SYS_STUDY_PhoneLayout
  Given a path with one card whose answer is a table of 20 columns
  When the learner shows the answer on each profile
  Then the table is in a wide block that scrolls sideways and the page fits the screen
```

```bash
seed w SEED_SUBJECT SEED_CORPUS SEED_PATH
WS=$(V w subject); WP=$(V w path); WL1=$(V w leaf1); WP1=$(V w p1)
HDR=$(python -c "print('| ' + ' | '.join('columna_%02d' % i for i in range(1, 21)) + ' |\n|' + '---|' * 20 + '\n| ' + ' | '.join('valor' for _ in range(20)) + ' |')")
jq -n --arg s "$WS" --arg p "$WP" --arg u "$WL1" --arg pa "$WP1" --arg back "$HDR" '{subject_id: $s, path_id: $p, items: [{type: "flashcard@1", unit_id: $u, body: {front: "Tabla"}, answer: {back: $back}, citations: [{passage_id: $pa, quote: "En un lugar de la Mancha"}]}]}' > "$WORK/wide-card.json"
curl -sf -X POST -H 'content-type: application/json' -d @"$WORK/wide-card.json" "http://127.0.0.1:$ORGANON_PORT/api/v1/add_items" > /dev/null
apiseq.py "$WORK/SEED_SESSION.json" --vars "$EVIDENCE/w.vars.json"
run_val.sh VAL_DEV_S07D_5 -- "browse.py --val VAL_DEV_S07D_5 --do goto:/#/today --do 'tap:[data-testid=show-answer]' --do 'expect-visible:[data-testid=answer] table' --do check:fits-width --do \"eval:!!document.querySelector('[data-testid=answer] table').closest('.wide-block')=true\" --do \"eval:(b => { b.scrollLeft = 150; return b.scrollLeft > 0; })(document.querySelector('[data-testid=answer] table').closest('.wide-block'))=true\" --do shot:wide-answer"
```

Pass condition: exit 0 and four screenshots `wide-answer-<profile>.png`. The answer is not rated, so the session state is the same for each profile.

```gherkin
Scenario: VAL_DEV_S07D_6 The Read section shows the unit text with its passages, locators and origin
  # covers: SYS_STUDY_ReadSection, SYS_STUDY_PhoneLayout
  Given the subject of VAL_DEV_S07D_1
  When the learner opens the Read section of leaf1 on each profile
  Then the title, each passage with a locator label and the source origin show
  And the page fits the screen and passes the accessibility check
```

```bash
S=$(V s subject); L1=$(V s leaf1)
api set_active_path "{\"subject_id\": \"$S\", \"path_id\": \"$(V s path)\"}" > /dev/null
N=$(api get_unit "{\"subject_id\": \"$S\", \"unit_id\": \"$L1\", \"format\": \"passages\"}" | jq '.passages | length')
LS=$(for U in $(api get_outline "{\"subject_id\": \"$S\"}" | jq -r '.. | objects | select(.is_leaf == true) | .unit_id'); do echo "$(api get_unit "{\"subject_id\": \"$S\", \"unit_id\": \"$U\", \"format\": \"passages\"}" | jq '[.passages[].text | length] | add // 0') $U"; done | awk '$1 > 0' | sort -n | head -1 | cut -d' ' -f2)
run_val.sh VAL_DEV_S07D_6 -- "browse.py --val VAL_DEV_S07D_6 --do goto:/#/read/$L1 --do 'expect-visible:[data-testid=read-title]' --do 'expect-count:[data-testid=passage]=$N' --do 'expect-count:[data-testid=passage-locator]=$N' --do 'expect-text:[data-testid=passage]:first-of-type=En un lugar de la Mancha' --do 'expect-text:[data-testid=read-origin]=es-quijote.md' --do check:fits-width --do check:touch-targets --do check:axe --do check:no-external --do check:console-clean --do goto:/?unit=short#/read/$LS --do 'expect-visible:[data-testid=read-title]' --do 'expect-visible:[data-testid=passage]:first-of-type' --do shot:read"
```

Pass condition: exit 0 and four screenshots `read-<profile>.png`. The screenshots show the leaf with the shortest text, because the full page of a long leaf is taller than the screenshot limit of WebKit (32767 pixels) on iPhone 14, or takes WebKit more than the 5 s screenshot timeout.

```gherkin
Scenario: VAL_DEV_S07D_7 The Review cards section shows only the cards, one at a time
  # covers: SYS_STUDY_CardSection
  Given a new subject whose session has the 3 self-rated cards and the 2 graded items of SEED_ITEMS
  When the learner opens Review cards on a phone
  Then the progress shows "1 of 3"
```

```bash
seed r SEED_SUBJECT SEED_CORPUS SEED_PATH SEED_ITEMS SEED_SESSION
run_val.sh VAL_DEV_S07D_7 -- "browse.py --val VAL_DEV_S07D_7 --profiles pixel7 --do goto:/#/review --do 'expect-text:[data-testid=session-progress]=1 of 3' --do 'expect-visible:[data-testid=show-answer]' --do check:fits-width --do shot:review"
```

Pass condition: exit 0. SEED_ITEMS has 3 `flashcard@1` items (self-rated), 1 `choice@1` and 1 `typed-answer@1` (both graded by a rule, as VAL_DEV_S07B_3 and VAL_DEV_S07B_4 show).

```gherkin
Scenario: VAL_DEV_S07D_8 The e2e tests pass
  # covers: SYS_STUDY_SessionStart, SYS_STUDY_RecallFirst
  When the verifier runs pytest
  Then no test fails
```

```bash
run_val.sh VAL_DEV_S07D_8 -- "python -m pytest -q tests testes"
```

Pass condition: exit 0.

After the last VAL: `serve.sh stop`.

```gherkin
Scenario: VAL_DEV_S07D_9 The item route opens one item as a test, grades it and shows the feedback
  # covers: SYS_STUDY_ExercisesAndTests, SYS_STUDY_AnswerFeedback, SYS_STUDY_PhoneLayout
  Given the subject of VAL_DEV_S07D_1 with the choice item item3 of SEED_ITEMS
  When the learner opens #/item/<item3>?context=test, picks the correct option, chooses Sure and submits on each profile
  Then the feedback shows the correct answer and the source link
  And the stored input of the item has the context test
```

```bash
S=$(V s subject); I3=$(V s item3)
api set_active_path "{\"subject_id\": \"$S\", \"path_id\": \"$(V s path)\"}" > /dev/null
run_val.sh VAL_DEV_S07D_9.1 -- "browse.py --val VAL_DEV_S07D_9 --do \"goto:/#/item/$I3?context=test\" --do 'frame:[data-testid=item-frame]' --do 'tap:role=radio[name=\"No hace mucho tiempo\"]' --do 'tap:role=button[name=\"Check\"]' --do frame:main --do 'tap:[data-testid=confidence-sure]' --do 'tap:[data-testid=item-submit]' --do 'expect-visible:[data-testid=feedback]' --do 'expect-text:[data-testid=correct-answer]=No hace mucho tiempo' --do 'expect-visible:[data-testid=source-link]' --do check:fits-width --do check:touch-targets --do check:no-external --do check:console-clean --do check:axe --do shot:item-route"
run_val.sh VAL_DEV_S07D_9.2 -- "test \"\$(sql $S \"select count(*) from input where item_id = '$I3' and context = 'test'\")\" = '[[4]]'"
```

Pass condition: each command exits 0, with four screenshots `item-route-<profile>.png`. `check:console-clean` runs before `check:axe` for the reason that VAL_DEV_S07D_2 gives. Command 2 proves one stored `test` input per profile (four profiles).

```gherkin
Scenario: VAL_DEV_S07D_10 The review card shows its front first and no face is mirrored
  # covers: SYS_STUDY_CardSection, SYS_STUDY_PhoneLayout
  Given the Review cards screen of the design
  When the learner opens it on each profile, iPhone 14 included, and taps "Show answer"
  Then the front with the prompt shows first, the back shows after the tap, and neither face is mirrored
```

```bash
run_val.sh VAL_DEV_S07D_10 -- "browse.py --val VAL_DEV_S07D_10 --do goto:file://$PWD/docs/design/screens/review.html --do 'expect-visible:.flip-front .flip-show' --do shot:flip-front --do 'click:.flip-front .flip-show' --do wait-ms:1500 --do shot:flip-back"
```

Pass condition: exit 0 and eight screenshots `flip-front-<profile>.png` and `flip-back-<profile>.png`, `iphone14` included. In each `flip-front` screenshot the prompt and "Show answer" read left to right; in each `flip-back` screenshot the answer and the rating buttons read left to right. `tests/e2e/test_flip_card.py` (run by VAL_DEV_S07D_8) compares the pixels of each face with a flat copy and with a mirrored copy on the same four profiles.

## 8. Out of scope

- Listen (S08C), Watch (S04B), Record recall, Write and History (S09C), confidence and pretests (S09A, S09C), flags (S09C).
- Media in items (S14C), renderer plugins (S15B).
- Offline use without the server: the server is needed; "offline" here means that no agent and no internet are needed.
