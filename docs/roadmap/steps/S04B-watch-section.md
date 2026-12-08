# S04B: Watch section

Wave 6. Model class: low-budget implementer (one media player view). Size: S. Slice: 4.

## 1. Goal

Fill the Watch section (`#/watch/<unit_id>`): play the audio or the video of one unit from its start time to its end time, with speed control and the last position of the learner.
After this step the learner can watch or listen to each media unit on the computer and on the phone.

- System requirements delivered: `SYS_STUDY_MediaSection`.
- Acceptance scenarios moved forward: `VAL_STUDY_SetUpPathWithAgent`, `VAL_STUDY_PhoneSession` ("the session has sections to ... watch").

## 2. Depends on

| Step | What it gives |
|---|---|
| S04A | The `media` ingestor: leaf units of audio and video sources with locators `{"start_s", "end_s"}` |
| S01B | The app shell and `sections/watch.js` |

The media route `GET /media/<subject_id>/<path>` with ranges comes from S03A.

## 3. Architecture slice

Component: `CMP_StudyViews`. Read first: [web-interface.md §2](../../architecture/web-interface.md#2-sections) row "Watch", [speech-and-audio.md §3](../../architecture/speech-and-audio.md) (the playback bar of the existing installation in `pscpp/web/static/app.js`: speed, ±15 s, position per recording, lock-screen controls), the D0 mockup `docs/design/screens/listen.html` (same player component).

### 3.1 Operations

| Operation | Who | Writes | Input | Output |
|---|---|---|---|---|
| `get_media_span` | W | no | `{"subject_id", "unit_id"}` | `{"unit_id", "title", "source_id", "source_title", "media_url": "/media/<subject_id>/raw/<sha256>.<ext>", "media_type": "audio" or "video", "mime": str, "start_s": float, "end_s": float, "last_position_s": float or null}`. Errors: `unknown_unit` (404); `not_media_unit` (422) when the unit locator has no `start_s` |
| `save_media_position` | W | yes | `{"subject_id", "unit_id", "position_s": float}` | `{"saved": true, "position_s": float}`. The value is clamped to `[start_s, end_s]` |

Module: `organon/ops/media_span.py`. It reads `unit` and `source` (tables of S03A and S03B).

Table (migration `0410_media_position.sql`, the next free number at merge time): `media_position(unit_id TEXT PRIMARY KEY REFERENCES unit(id), position_s REAL NOT NULL, saved_at TEXT NOT NULL)`.

### 3.2 View

`organon/web/static/js/sections/watch.js`, `render(main, {unit_id})`:

1. Calls `get_media_span`. It makes an `audio` or `video` element `data-testid="watch-media"` with `preload="metadata"`, `playsinline`, and `src` = `media_url` plus the media fragment `#t=<start_s>,<end_s>`. It sets `data-start` and `data-end` attributes with the span.
2. After `loadedmetadata`, it sets `currentTime` to `last_position_s` when it is in the span, else to `start_s`.
3. When `currentTime` reaches `end_s`, it pauses and shows the "end of unit" state `data-testid="watch-ended"`.
4. Controls, each a `button` of the design system: play/pause `data-testid="watch-play"`, back 15 s `data-testid="watch-back"`, forward 15 s `data-testid="watch-forward"`, never outside the span; speed `select` `data-testid="watch-speed"` with 0.75, 1, 1.25, 1.5, 1.75 and 2 (default 1; the choice is kept in `localStorage` key `organon.speed`).
5. Position save: `save_media_position` on pause, on each control, every 15 s while it plays, and on `pagehide`.
6. Media Session API where the browser has it: title, and the actions play, pause, seekbackward, seekforward (lock-screen controls).
7. The time label `data-testid="watch-time"` shows the time from the start of the unit, `m:ss / m:ss`.
8. A link to the source in the Corpus section.

### 3.3 Must not change

The media route and the ingestors, `organon/web/static/js/{api,state,router,nav,main}.js`, other section modules, `pscpp/`, `testes/`, `tools/verify/`, `tests/fixtures/corpus/`.

## 4. Frameworks and libraries

No new package or library. Tests use pytest 9.2.0 and Playwright 1.65.3.

Playwright's Chromium has no AAC and no H.264 decoder. The fixture media are AAC and H.264. So the VALs that need real playback run on the `iphone14` profile (WebKit with GStreamer, which `playwright install --with-deps webkit` installs). The other profiles check the layout, the controls, the span attributes and the saved position through the API.

## 5. Files to create or change

```text
organon/ops/media_span.py
organon/store/migrations/0410_media_position.sql
organon/web/static/js/sections/watch.js
organon/web/static/css/app.css           player styles from the design
tests/integration/test_media_span.py
tests/e2e/test_watch_section.py
```

## 6. Tests to write first

| Test | Proves |
|---|---|
| `test_media_span.py::test_span_of_audio_leaf` | For a leaf of the audio fixture, `start_s` and `end_s` equal its locator and `media_url` is under `/media/` |
| `test_media_span.py::test_text_unit_is_not_media` | A leaf of the Markdown fixture gives 422 `not_media_unit` |
| `test_media_span.py::test_position_is_clamped_and_kept` | A position past `end_s` is saved as `end_s`; `get_media_span` returns it |
| `test_watch_section.py::test_span_attributes_and_fragment` | `watch-media` has `data-start`, `data-end` and a `src` that ends with `#t=<start>,<end>` |
| `test_watch_section.py::test_speed_choice_is_kept` | Choosing 1.5 sets `playbackRate` 1.5 and stays after a reload |
| `test_watch_section.py::test_controls_stay_in_span` | With a stubbed media element, back 15 s at the start keeps `start_s`; forward 15 s at the end keeps `end_s` |

## 7. VALs

Setup: [protocol §3](../verification-protocol.md#3-setup-from-a-clean-clone) with `STEP=S04B`, `organon setup` (the whisper model), then `serve.sh start`, SEED_SUBJECT of [protocol §7.3](../verification-protocol.md#73-seeds), and this step seed:

The Watch section shows the active subject, so these VALs run on a server with their own data home, which shares the models.

```bash
serve.sh stop
export MAIN_HOME=$ORGANON_HOME ORGANON_HOME=$WORK/home-s04b
mkdir -p "$ORGANON_HOME" "$MAIN_HOME/models"
ln -sfn "$MAIN_HOME/models" "$ORGANON_HOME/models"
organon setup
serve.sh start
cat > $WORK/seed_subject.json <<'EOF'
{"steps": [{"op": "create_subject", "body": {"title": "Spanish", "language": "es"}, "save": {"subject": ".subject_id"}}]}
EOF
apiseq.py $WORK/seed_subject.json --vars $EVIDENCE/vars.json
S=$(jq -r .subject $EVIDENCE/vars.json)
cat > $WORK/seed_media.json <<EOF
{"steps": [
  {"op": "add_source", "body": {"subject_id": "$S", "file_path": "$PWD/tests/fixtures/corpus/es-quijote-90s.m4a", "type": "audio", "language": "es", "title": "Quijote audio"}, "save": {"asrc": ".source_id", "ajob": ".job_id"}},
  {"op": "get_job", "body": {"job_id": "\${ajob}"}, "until": ".state == \"done\"", "timeout_s": 900},
  {"op": "get_outline", "body": {"subject_id": "$S", "source_id": "\${asrc}"}, "save": {"aleaf": "[.. | objects | select(.is_leaf == true)][0].unit_id"}},
  {"op": "get_media_span", "body": {"subject_id": "$S", "unit_id": "\${aleaf}"}, "save": {"astart": ".start_s", "aend": ".end_s"}, "expect": ".media_type == \"audio\" and .end_s > .start_s"}
]}
EOF
apiseq.py $WORK/seed_media.json --vars $EVIDENCE/vars.json
U=$(jq -r .aleaf $EVIDENCE/vars.json); A0=$(jq -r .astart $EVIDENCE/vars.json); A1=$(jq -r .aend $EVIDENCE/vars.json)
```

```gherkin
Scenario: VAL_DEV_S04B_1 The Watch section shows the span of the unit on every profile
  # covers: SYS_STUDY_MediaSection
  Given an audio source with leaf units
  When the learner opens the Watch section of the first leaf
  Then the media element has the start and end of the unit, the controls are there, and the page passes the layout checks
```

```bash
run_val.sh VAL_DEV_S04B_1 -- "browse.py --val VAL_DEV_S04B_1 --do goto:/#/watch/$U --do expect-visible:[data-testid=watch-media] --do 'eval:Number(document.querySelector(\"[data-testid=watch-media]\").dataset.start)=$A0' --do 'eval:Number(document.querySelector(\"[data-testid=watch-media]\").dataset.end)=$A1' --do 'eval:document.querySelector(\"[data-testid=watch-media]\").getAttribute(\"src\").includes(\"#t=\")=true' --do expect-visible:[data-testid=watch-play] --do expect-visible:[data-testid=watch-back] --do expect-visible:[data-testid=watch-forward] --do expect-visible:[data-testid=watch-speed] --do check:fits-width --do check:touch-targets --do check:axe --do check:no-external --do check:console-clean --do shot:watch"
```

Pass condition: exit 0.

```gherkin
Scenario: VAL_DEV_S04B_2 Speed control changes the playback rate
  # covers: SYS_STUDY_MediaSection
  Given the Watch section of the first leaf
  When the learner chooses the speed 1.5
  Then the media element plays at 1.5 and the choice stays after a reload
```

```bash
run_val.sh VAL_DEV_S04B_2 -- "browse.py --val VAL_DEV_S04B_2 --profiles desktop,phone360,iphone14 --do goto:/#/watch/$U --do 'eval:(() => { const s = document.querySelector(\"[data-testid=watch-speed]\"); s.value = \"1.5\"; s.dispatchEvent(new Event(\"change\")); return true; })()=true' --do 'eval:document.querySelector(\"[data-testid=watch-media]\").playbackRate=1.5' --do 'goto:/?reload=1#/watch/$U' --do wait-ms:500 --do 'eval:document.querySelector(\"[data-testid=watch-media]\").playbackRate=1.5'"
```

Pass condition: exit 0.

```gherkin
Scenario: VAL_DEV_S04B_3 Playback starts at the unit start, stops at its end, and keeps the last position
  # covers: SYS_STUDY_MediaSection
  # limit: webkit-only (Playwright Chromium has no AAC decoder)
  Given the Watch section on the iPhone profile
  When the learner taps play, waits 3 seconds and taps pause
  Then the time is in the span, the saved position is after the start, and a reload starts at the saved position
```

```bash
run_val.sh VAL_DEV_S04B_3.1 -- "browse.py --val VAL_DEV_S04B_3 --profiles iphone14 --do goto:/#/watch/$U --do wait-ms:1000 --do tap:[data-testid=watch-play] --do wait-ms:3000 --do tap:[data-testid=watch-play] --do wait-ms:500 --do 'eval:(() => { const m = document.querySelector(\"[data-testid=watch-media]\"); return m.currentTime >= $A0 + 1 && m.currentTime <= $A1; })()=true' --do shot:played"
run_val.sh VAL_DEV_S04B_3.2 -- "curl -sf -X POST -H 'content-type: application/json' -d '{\"subject_id\": \"$S\", \"unit_id\": \"$U\"}' http://127.0.0.1:$ORGANON_PORT/api/v1/get_media_span | jq -e '.last_position_s >= ($A0 + 1) and .last_position_s <= $A1'"
run_val.sh VAL_DEV_S04B_3.3 -- "P=\$(curl -sf -X POST -H 'content-type: application/json' -d '{\"subject_id\": \"$S\", \"unit_id\": \"$U\"}' http://127.0.0.1:$ORGANON_PORT/api/v1/get_media_span | jq .last_position_s); browse.py --val VAL_DEV_S04B_3 --profiles iphone14 --do goto:/#/watch/$U --do wait-ms:1500 --do \"eval:Math.abs(document.querySelector('[data-testid=watch-media]').currentTime - \$P) < 1=true\""
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S04B_4 The end of the span stops playback
  # covers: SYS_STUDY_MediaSection
  # limit: webkit-only (Playwright Chromium has no AAC decoder)
  Given a saved position 2 seconds before the end of the unit
  When the learner plays the unit
  Then playback stops at the end of the unit and the end state shows
```

```bash
P2=$(python -c "print($A1 - 2)")
run_val.sh VAL_DEV_S04B_4.1 -- "curl -sf -X POST -H 'content-type: application/json' -d '{\"subject_id\": \"$S\", \"unit_id\": \"$U\", \"position_s\": $P2}' http://127.0.0.1:$ORGANON_PORT/api/v1/save_media_position | jq -e '.saved == true'"
run_val.sh VAL_DEV_S04B_4.2 -- "browse.py --val VAL_DEV_S04B_4 --profiles iphone14 --do goto:/#/watch/$U --do wait-ms:1000 --do tap:[data-testid=watch-play] --do wait-ms:4000 --do expect-visible:[data-testid=watch-ended] --do 'eval:(() => { const m = document.querySelector(\"[data-testid=watch-media]\"); return m.paused && m.currentTime <= $A1 + 0.5; })()=true' --do shot:ended"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S04B_5 A text unit gives a typed error
  # covers: SYS_STUDY_MediaSection
  Given a leaf unit of a text source
  When the web interface asks for its media span
  Then the answer is 422 with not_media_unit
```

```bash
cat > $WORK/seed_text.json <<EOF
{"steps": [
  {"op": "add_source", "body": {"subject_id": "$S", "file_path": "$PWD/tests/fixtures/corpus/es-quijote.md", "type": "text", "language": "es", "title": "Quijote texto"}, "save": {"tsrc": ".source_id", "tjob": ".job_id"}},
  {"op": "get_job", "body": {"job_id": "\${tjob}"}, "until": ".state == \"done\""},
  {"op": "get_outline", "body": {"subject_id": "$S", "source_id": "\${tsrc}"}, "save": {"tleaf": "[.. | objects | select(.is_leaf == true)][0].unit_id"}},
  {"op": "get_media_span", "body": {"subject_id": "$S", "unit_id": "\${tleaf}"}, "expect_status": 422, "expect": ".errors[0].code == \"not_media_unit\""}
]}
EOF
run_val.sh VAL_DEV_S04B_5 -- "apiseq.py $WORK/seed_text.json --vars $EVIDENCE/vars.json"
```

Pass condition: exit 0.

```gherkin
Scenario: VAL_DEV_S04B_6 The tests of the step pass
  # covers: SYS_STUDY_MediaSection
  Given the clean clone
  When the verifier runs pytest
  Then no test fails
```

```bash
run_val.sh VAL_DEV_S04B_6 -- "python -m pytest -q tests testes"
```

Pass condition: exit 0.

After the last VAL:

```bash
serve.sh stop
export ORGANON_HOME=$MAIN_HOME
```

## 8. Out of scope

- Playback as active study time (S10A counts it through `post_activity` with `kind = playback`).
- The Listen section for narration (S08C), which reuses the player component of this step.
- Video chapters in the unit tree and the media download through `yt-dlp` (S04A).
