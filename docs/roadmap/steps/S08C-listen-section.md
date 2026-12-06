# S08C: Listen section

Wave 9. Model class: low-budget implementer (one player view). Size: S. Slice: 8.

## 1. Goal

Add the Listen section: it plays the generated speech of the narrations of the active path on the computer and on the phone, with the narration text, the source link, speed control, steps of 15 s, the last position per narration and the lock-screen controls of the phone.

- System requirements delivered: `SYS_STUDY_NarrationPlayback`.
- Acceptance scenarios moved forward: `VAL_STUDY_PhoneSession` (the "listen" section).

## 2. Depends on

| Step | What it gives |
|---|---|
| S08B | `list_narrations`, `get_narration`, speech files at `speech_url` with range requests |
| S07D | The study views pattern, the source link view route `#/source/<item_id>` (S06C through S07D), the shell navigation item `listen` (S01B) |

## 3. Architecture slice

Components: `CMP_StudyViews` (Listen), `CMP_WebShell` (navigation).
Read first: [web-interface.md §2 and §4](../../architecture/web-interface.md), [speech-and-audio.md §1 and §3](../../architecture/speech-and-audio.md), the approved mockup `docs/design/listen.html` (D0), the reuse note: the playback bar of `pscpp/web/static/app.js` (speed, ±15 s, position per recording, lock-screen controls) moves into this module.

### 3.1 Module and behavior

| Module | Behavior |
|---|---|
| `organon/web/static/js/sections/listen.js` | Route `#/listen` (list of the narrations of the active path) and `#/listen/<narration_id>` (player). Renders `<main data-section="listen">` |
| `organon/web/static/js/player.js` | `createPlayer(container, {src, positionKey, onActivity})`: one `<audio preload="metadata">`, buttons back 15 s, play or pause, forward 15 s, a speed `select` (0.75, 1, 1.25, 1.5, 1.75, 2), a time slider. It saves the position to `localStorage` key `organon.pos.<positionKey>` each 5 s and on pause, and restores it on load. It sets `navigator.mediaSession.metadata` and the action handlers `play`, `pause`, `seekbackward`, `seekforward` where the browser has them |
| `organon/web/static/css/listen.css` | Layout from the design tokens; one column below 600 pixels; each control at least 44 × 44 pixels |

The list shows each narration title (the item prompt or the unit title), its length and a play control. The player shows the narration text (rendered with the render pipeline of S07C, raw HTML off), and a source link: to `#/source/<item_id>` for an item narration, to `#/read/<unit_id>` for a unit narration.
A narration without a speech file shows the text and the message "Speech is not ready", with no play control.
The player calls `onActivity` each 30 s while it plays. Until S10C connects it to `post_activity`, `onActivity` is a function that does nothing.

`data-testid` values: `listen-list`, `listen-row`, `listen-player`, `listen-audio`, `listen-play`, `listen-back15`, `listen-fwd15`, `listen-speed`, `listen-text`, `listen-source`, `listen-not-ready`.

### 3.2 Operations used

`list_narrations`, `get_narration` (S08B). No new operation.

### 3.3 Must not change

The server code, the operations, `pscpp/`, `tools/verify/`, `tests/fixtures/corpus/`, the shell layout of S01B (this step only fills the Listen page).

## 4. Frameworks and libraries

No new library. Plain ES modules ([decision 0019](../../decisions/0019-web-stack.md)). Tests: playwright 1.65.3, pytest 9.2.0.

## 5. Files to create or change

```text
organon/web/static/js/sections/listen.js
organon/web/static/js/player.js
organon/web/static/css/listen.css
tests/e2e/test_listen.py
```

## 6. Tests to write first

| Test | Proves |
|---|---|
| `test_listen.py::test_list_shows_each_narration_of_active_path` | With two seeded narrations, the list has two rows in path order |
| `test_listen.py::test_speed_select_sets_playback_rate` | Choosing 1.5 gives `audio.playbackRate == 1.5` |
| `test_listen.py::test_position_restores_after_reload` | Setting `currentTime` to 2 and pausing, then a reload, gives `currentTime` 2 within 0.5 s |
| `test_listen.py::test_back15_never_goes_below_zero` | At 5 s, back 15 s gives 0 |
| `test_listen.py::test_source_link_targets` | An item narration links to `#/source/<item_id>`, a unit narration to `#/read/<unit_id>` |
| `test_listen.py::test_not_ready_without_file` | A narration whose job did not run shows `listen-not-ready` |

The e2e tests use `ORGANON_SPEECH_ENGINE=fake`.

## 7. VALs

Setup: [protocol §3](../verification-protocol.md#3-setup-from-a-clean-clone) with `STEP=S08C`, `organon setup`, `serve.sh start`, then SEED_SUBJECT, SEED_CORPUS, SEED_PATH, SEED_ITEMS, SEED_NARRATION (from [S08B](S08B-speech.md#7-vals)), then `curl -sf -X POST -H 'content-type: application/json' -d '{}' http://127.0.0.1:$ORGANON_PORT/api/v1/_test/run_jobs`.

Limit: the Playwright builds of Chromium have no AAC decoder, and WebKit on Linux may not have one. So the VALs check the player state, the speed, the position and the file route, not the sound. A demonstration on a real phone completes the `D` part of `SYS_STUDY_NarrationPlayback`.

```gherkin
Scenario: VAL_DEV_S08C_1 The Listen section lists the narrations and fits the phone
  # covers: SYS_STUDY_NarrationPlayback
  Given two narrations with speech files on the active path
  When the learner opens the Listen section on the computer and on the phone
  Then the list has two rows, the page fits the screen, the targets are large enough and no accessibility violation is serious
```

```bash
run_val.sh VAL_DEV_S08C_1 -- "browse.py --val VAL_DEV_S08C_1 --do goto:/#/listen --do 'expect-count:[data-testid=listen-row]=2' --do check:fits-width --do check:touch-targets --do check:axe --do check:no-external --do check:console-clean --do shot:listen-list"
```

Pass condition: exit 0 (all four profiles), and four files `listen-list-<profile>.png` exist.

```gherkin
Scenario: VAL_DEV_S08C_2 The player shows the text and the source link, with speed and steps
  # covers: SYS_STUDY_NarrationPlayback
  Given the Listen list
  When the learner taps the first row
  Then the player shows the narration text with "Mancha" and a source link to the item
  And the speed control sets the playback rate to 1.5
  And the audio source is the speech file of the narration
```

```bash
run_val.sh VAL_DEV_S08C_2 -- "browse.py --val VAL_DEV_S08C_2 --do goto:/#/listen --do 'tap:[data-testid=listen-row] >> nth=0' --do 'expect-visible:[data-testid=listen-player]' --do 'expect-text:[data-testid=listen-text]=Mancha' --do 'eval:document.querySelector(\"[data-testid=listen-source]\").getAttribute(\"href\").startsWith(\"#/source/\")=true' --do 'eval:document.querySelector(\"[data-testid=listen-audio]\").getAttribute(\"src\").endsWith(\".m4a\")=true' --do 'eval:(()=>{const s=document.querySelector(\"[data-testid=listen-speed]\");s.value=\"1.5\";s.dispatchEvent(new Event(\"change\"));return document.querySelector(\"[data-testid=listen-audio]\").playbackRate})()=1.5' --do check:fits-width --do check:touch-targets --do check:axe --do check:console-clean --do shot:listen-player"
```

Pass condition: exit 0 on all four profiles.

```gherkin
Scenario: VAL_DEV_S08C_3 The speech file is served for the phone browser
  # covers: SYS_STUDY_NarrationPlayback
  Given the first narration
  When the verifier asks for the start of its speech file with a range request
  Then the server answers 206 with the content type audio/mp4
```

```bash
run_val.sh VAL_DEV_S08C_3 -- "S=\$(jq -r .subject $EVIDENCE/vars.json); N=\$(jq -r .n1 $EVIDENCE/vars.json); U=\$(curl -sf -X POST -H 'content-type: application/json' -d \"{\\\"subject_id\\\": \\\"\$S\\\", \\\"narration_id\\\": \\\"\$N\\\"}\" http://127.0.0.1:$ORGANON_PORT/api/v1/get_narration | jq -r .speech_url); curl -s -o /dev/null -w '%{http_code} %{content_type}' -H 'Range: bytes=0-1023' http://127.0.0.1:$ORGANON_PORT\$U | grep -qx '206 audio/mp4'"
```

Pass condition: exit 0.

```gherkin
Scenario: VAL_DEV_S08C_4 The last position stays after a reload
  # covers: SYS_STUDY_NarrationPlayback
  Given the player of the first narration
  When the learner moves to 2 s, pauses and opens the page again
  Then the player starts at 2 s
```

```bash
run_val.sh VAL_DEV_S08C_4 -- "browse.py --val VAL_DEV_S08C_4 --profiles desktop,phone360,pixel7 --do goto:/#/listen --do 'tap:[data-testid=listen-row] >> nth=0' --do 'eval:(()=>{const a=document.querySelector(\"[data-testid=listen-audio]\");a.currentTime=2;a.dispatchEvent(new Event(\"pause\"));return true})()=true' --do 'goto:/#/listen' --do 'tap:[data-testid=listen-row] >> nth=0' --do wait-ms:500 --do 'eval:Math.round(Number(localStorage.getItem(Object.keys(localStorage).find(k=>k.startsWith(\"organon.pos.\")))))=2' --do shot:listen-position"
```

Pass condition: exit 0. Limit: `chromium-only` (WebKit does not set `currentTime` before the media metadata loads without a decoder).

```gherkin
Scenario: VAL_DEV_S08C_5 The e2e tests pass
  # covers: SYS_STUDY_NarrationPlayback
  Given the clean clone
  When the verifier runs the e2e tests of the step
  Then no test fails
```

```bash
run_val.sh VAL_DEV_S08C_5 -- "ORGANON_SPEECH_ENGINE=fake python -m pytest -q tests/e2e/test_listen.py"
```

Pass condition: exit 0.

After the last VAL: `serve.sh stop`.

## 8. Out of scope

- Active time from playback (S10C connects `onActivity` to `post_activity`).
- The Watch section for source media (S04B).
- A download of speech files for use without the computer.
