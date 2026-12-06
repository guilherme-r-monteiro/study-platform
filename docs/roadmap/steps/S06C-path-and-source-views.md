# S06C: Path setup section and source link view

Wave 7. Model class: low-budget implementer (two views over existing operations). Size: M. Slice: 6.

## 1. Goal

Show each learning path in the browser with its goal and its units, let the learner choose the active path and change the deadline, the time target and the voice settings.
Show the source link of a learning item: the text of its unit, the cited quote marked in place, and the origin of its source.

- System requirements delivered: `SYS_STUDY_PathAccept` (the stored path shows in the web interface), `SYS_STUDY_PathChoice`, `SYS_STUDY_PathSettingsView`, `SYS_STUDY_SourceLinkView`, `SYS_STUDY_VoiceSettings` (view).
- Acceptance scenarios moved forward: `VAL_STUDY_SetUpPathWithAgent` (the browser shows the path with its goal), `VAL_STUDY_GoalShapesPath`, `VAL_STUDY_ItemTracesToSource` (passes end to end after this step).

## 2. Depends on

| Step | What it gives |
|---|---|
| S06B | `get_item_source`, `list_items`, items of SEED_ITEMS |
| S06A | `list_paths`, `get_path`, `set_active_path`, `update_path_settings` |
| S07C | `organon/web/static/js/render.js`: `renderMarkdown(container, markdown, options)` |
| S01B (through S07C) | The app shell: routes, navigation, section modules, design tokens, the active subject in the shell state |

## 3. Architecture slice

Components: `CMP_SetupViews` (Path setup), `CMP_StudyViews` (Source link).
Read first: [web-interface.md §2 and §4](../../architecture/web-interface.md), the mockups "Path setup" and the item view of `docs/design/` (D0), README [§8.1](../README.md#81-interface-ledger) (web routes).

### 3.1 Path setup section (`#/paths`)

Module: `organon/web/static/js/sections/paths.js`, registered in the shell as the section `paths`.

| Part | Content | `data-testid` |
|---|---|---|
| Path list | One card per path of `list_paths`: title, goal, unit count, deadline, version; the active path has the text "Active" | `path-card` (attribute `data-path-id`), `path-goal`, `path-active` |
| Choose | A button "Make active" on each card that is not active; it calls `set_active_path` and redraws the list | `make-active` |
| Select | A tap or click on a card selects its path. At start the active path is selected. The selected card has `aria-current="true"` | `path-card` |
| Units | A list of the units of the selected path (`get_path`), in order, each with its title and minutes | `path-unit` |
| Settings form | `input type="date"` for the deadline (empty means no deadline), 7 `input type="number"` (0 to 1440) for the minutes of Monday to Sunday, `input type="date"` for "valid from" (default today), a text input for the voice, a text input for the voice language; a button "Save" that calls `update_path_settings` | `deadline`, `minutes-mon` … `minutes-sun`, `valid-from`, `voice`, `voice-language`, `save-settings`; an API error of a field shows in an element with the test id `<field test id>-error`, for example `voice-language-error` |
| Result | After "Save": the text "Saved" in a status region with `role="status"`; on an error, each `errors[].message` next to its field | `settings-status` |

Each form control has a visible `label`. Touch targets are at least 44 × 44 CSS pixels. Below 600 pixels the cards and the form are one column.
The path plugins page (`#/paths/plugins`) belongs to S02D; this step adds a link to it on the section and changes nothing in it.

### 3.2 Source link view (`#/source/<item_id>`)

Module: `organon/web/static/js/sections/source.js`.

| Part | Content | `data-testid` |
|---|---|---|
| Unit title | `unit.title` and the path of titles from the root | `source-unit-title` |
| Unit text | `unit.text` rendered with `renderMarkdown`. Each citation quote of the item is wrapped in `<mark>` at its first match in the rendered text (text match after the same normalization as S05B: case and white space folded) | `source-unit-text`, `source-quote` (each `mark`) |
| Origin | Source title, type, the URL as a link (`rel="noopener"`, opens in a new tab) or the file path as text, the date of entry, the first 12 characters of the SHA-256 | `source-origin`, `source-origin-url` or `source-origin-path`, `source-entered`, `source-sha` |
| Back | A link back to the page that opened the view (`history.back()`), at least 44 pixels high | `source-back` |

Other steps link to this view with `#/source/<item_id>` (S07D feedback).

### 3.3 Must not change

The API operations and their shapes, `render.js` (S07C), the shell modules of S01B except the registration of the two sections, `pscpp/`, `tools/verify/`, `tests/fixtures/corpus/`.

## 4. Frameworks and libraries

No new library. Plain ES modules ([decision 0019](../../decisions/0019-web-stack.md)). The tests use Playwright 1.65.3 from the `dev` extra.

## 5. Files to create or change

```text
organon/web/static/js/sections/paths.js
organon/web/static/js/sections/source.js
organon/web/static/js/lib/mark-quotes.js     markQuotes(container, quotes) -> number of marks
organon/web/static/css/sections/paths.css
organon/web/static/css/sections/source.css
organon/web/static/js/routes.js              registers paths and source (S01B file; only the two entries)
tests/e2e/test_paths_section.py
tests/e2e/test_source_view.py
tests/e2e/test_mark_quotes.py
```

## 6. Tests to write first

| Test | Proves |
|---|---|
| `test_mark_quotes.py::test_marks_first_match_case_folded` | On a page with "En un lugar de la Mancha", the quote "en un LUGAR de la mancha" gives one `mark` |
| `test_mark_quotes.py::test_no_match_gives_no_mark` | A quote that is not in the text gives 0 marks and no error |
| `test_paths_section.py::test_lists_paths_with_goal_and_units` | With two seeded paths, two `path-card` elements show their goals; the units of the selected path show in order |
| `test_paths_section.py::test_make_active_calls_api` | A click on `make-active` makes `list_paths` report the other path as active |
| `test_paths_section.py::test_save_settings_writes_time_target_and_voice` | After "Save", `get_path` has the new minutes, deadline and voice |
| `test_paths_section.py::test_error_shows_next_to_field` | A voice language of one character shows the message of the API next to `voice-language` |
| `test_source_view.py::test_shows_unit_quote_and_origin` | The view of an item shows the unit title, one `source-quote` and the SHA prefix of the source |

The e2e tests start `organon serve` on a free port with a temporary `ORGANON_HOME`, and seed it through the API.

## 7. VALs

Setup: [protocol §3](../verification-protocol.md#3-setup-from-a-clean-clone) with `STEP=S06C`, then:

```bash
serve.sh start
api() { curl -s -X POST -H 'content-type: application/json' -d "$2" "http://127.0.0.1:$ORGANON_PORT/api/v1/$1"; }
export -f api
for s in SEED_SUBJECT SEED_CORPUS SEED_PATH SEED_ITEMS; do apiseq.py "$WORK/$s.json" --vars "$EVIDENCE/vars.json"; done
S=$(jq -r .subject "$EVIDENCE/vars.json"); P=$(jq -r .path "$EVIDENCE/vars.json"); I1=$(jq -r .item1 "$EVIDENCE/vars.json")
L3=$(api get_outline "{\"subject_id\": \"$S\"}" | jq -r '[.. | objects | select(.is_leaf == true)][2].unit_id')
api put_path "{\"subject_id\": \"$S\", \"document\": {\"schema_version\": 1, \"id\": \"spanish-test\", \"title\": \"Spanish test\", \"goal\": \"written test\", \"time_target\": {\"valid_from\": \"2026-12-01\", \"minutes\": {\"mon\": 20, \"tue\": 20, \"wed\": 20, \"thu\": 20, \"fri\": 20, \"sat\": 0, \"sun\": 0}}, \"units\": [\"$L3\"]}}" > /dev/null
```

The active path is `spanish-travel` (SEED_PATH).

```gherkin
Scenario: VAL_DEV_S06C_1 The browser shows each path with its goal and its units
  # covers: SYS_STUDY_PathAccept, SYS_STUDY_PathSettingsView
  Given two paths over one corpus, spanish-travel (active) and spanish-test
  When the learner opens the Path setup section on a computer and on phones
  Then two path cards show, spanish-travel with the goal "travel" and the mark "Active"
  And the units of spanish-travel show in order
  And the page fits the screen, has large touch targets, has no serious accessibility violation and loads nothing from outside
```

```bash
run_val.sh VAL_DEV_S06C_1 -- "browse.py --val VAL_DEV_S06C_1 --do goto:/#/paths --do 'expect-count:[data-testid=path-card]=2' --do 'expect-text:[data-path-id=spanish-travel] [data-testid=path-goal]=travel' --do 'expect-visible:[data-path-id=spanish-travel] [data-testid=path-active]' --do 'expect-text:[data-path-id=spanish-test] [data-testid=path-goal]=written test' --do 'expect-count:[data-testid=path-unit]=2' --do check:fits-width --do check:touch-targets --do check:axe --do check:no-external --do check:console-clean --do shot:paths"
```

Pass condition: exit 0, and `$EVIDENCE/VAL_DEV_S06C_1/` has `paths-desktop.png`, `paths-phone360.png`, `paths-pixel7.png`, `paths-iphone14.png`.

```gherkin
Scenario: VAL_DEV_S06C_2 The learner chooses the active path with a tap
  # covers: SYS_STUDY_PathChoice
  Given spanish-travel is active
  When the learner taps "Make active" on spanish-test on a phone
  Then the card of spanish-test shows "Active" and the API reports spanish-test as active
```

```bash
run_val.sh VAL_DEV_S06C_2.1 -- "browse.py --val VAL_DEV_S06C_2 --profiles pixel7 --do goto:/#/paths --do 'tap:[data-path-id=spanish-test] [data-testid=make-active]' --do 'expect-visible:[data-path-id=spanish-test] [data-testid=path-active]' --do 'expect-hidden:[data-path-id=spanish-travel] [data-testid=path-active]' --do shot:active"
run_val.sh VAL_DEV_S06C_2.2 -- "api list_paths '{\"subject_id\": \"$S\"}' | jq -e '[.paths[] | select(.active) | .path_id] == [\"spanish-test\"]'"
run_val.sh VAL_DEV_S06C_2.3 -- "api set_active_path '{\"subject_id\": \"$S\", \"path_id\": \"spanish-travel\"}' | jq -e '.path_id == \"spanish-travel\"'"
```

Pass condition: each command exits 0. Command 3 restores the active path for the next VALs.

```gherkin
Scenario: VAL_DEV_S06C_3 The learner changes the deadline, the time target and the voice
  # covers: SYS_STUDY_PathSettingsView, SYS_STUDY_VoiceSettings
  Given spanish-travel is active
  When the learner sets the deadline 2027-03-01, 45 minutes on Monday valid from 2026-12-07 and the voice em_alex on a phone and saves
  Then the page shows "Saved"
  And get_path returns the new deadline, the new Monday minutes in the history and the voice em_alex
```

```bash
run_val.sh VAL_DEV_S06C_3.1 -- "browse.py --val VAL_DEV_S06C_3 --profiles phone360 --do goto:/#/paths --do 'tap:[data-path-id=spanish-travel]' --do 'fill:[data-testid=deadline]=2027-03-01' --do 'fill:[data-testid=valid-from]=2026-12-07' --do 'fill:[data-testid=minutes-mon]=45' --do 'fill:[data-testid=voice]=em_alex' --do 'fill:[data-testid=voice-language]=es' --do 'tap:[data-testid=save-settings]' --do 'expect-text:[data-testid=settings-status]=Saved' --do check:fits-width --do shot:saved"
run_val.sh VAL_DEV_S06C_3.2 -- "api get_path '{\"subject_id\": \"$S\", \"path_id\": \"$P\"}' | jq -e '.deadline == \"2027-03-01\" and .voice.voice == \"em_alex\" and ([.time_target_history[] | select(.valid_from == \"2026-12-07\") | .minutes.mon] == [45])'"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S06C_4 A settings error shows next to its field
  # covers: SYS_STUDY_PathSettingsView
  Given the Path setup section
  When the learner saves a voice language of one character
  Then the message of the API shows next to the voice language field and the stored voice does not change
```

```bash
run_val.sh VAL_DEV_S06C_4.1 -- "browse.py --val VAL_DEV_S06C_4 --profiles desktop --do goto:/#/paths --do 'click:[data-path-id=spanish-travel]' --do 'fill:[data-testid=voice-language]=e' --do 'click:[data-testid=save-settings]' --do 'expect-visible:[data-testid=voice-language-error]' --do shot:error"
run_val.sh VAL_DEV_S06C_4.2 -- "api get_path '{\"subject_id\": \"$S\", \"path_id\": \"$P\"}' | jq -e '.voice.language == \"es\"'"
```

Pass condition: each command exits 0. The error element of a field has the `data-testid` `<field testid>-error`.

```gherkin
Scenario: VAL_DEV_S06C_5 The source link shows the unit text, the quote and the origin
  # covers: SYS_STUDY_SourceLinkView
  Given the first item of SEED_ITEMS, which cites Q1
  When the learner opens its source link on a computer and on phones
  Then the view shows the unit title, the unit text with the quote marked, the file path of the source and the first 12 characters of its SHA-256
  And the page fits the screen and passes the accessibility check
```

```bash
SHA12=$(sha256sum tests/fixtures/corpus/es-quijote.md | cut -c1-12)
run_val.sh VAL_DEV_S06C_5 -- "browse.py --val VAL_DEV_S06C_5 --do goto:/#/source/$I1 --do 'expect-visible:[data-testid=source-unit-title]' --do 'expect-text:[data-testid=source-quote]=En un lugar de la Mancha' --do 'expect-text:[data-testid=source-origin-path]=es-quijote.md' --do 'expect-text:[data-testid=source-sha]=$SHA12' --do 'expect-visible:[data-testid=source-entered]' --do check:fits-width --do check:touch-targets --do check:axe --do check:no-external --do check:console-clean --do shot:source"
```

Pass condition: exit 0 and four screenshots `source-<profile>.png`.

```gherkin
Scenario: VAL_DEV_S06C_6 The e2e tests pass
  # covers: SYS_STUDY_PathChoice, SYS_STUDY_SourceLinkView
  When the verifier runs pytest
  Then no test fails
```

```bash
run_val.sh VAL_DEV_S06C_6 -- "python -m pytest -q tests testes"
```

Pass condition: exit 0.

After the last VAL: `serve.sh stop`.

## 8. Out of scope

- The path plugins page `#/paths/plugins` (S02D).
- A list of voices from the speech engine (S08B can replace the text input with a list).
- The Corpus section (S03E) and the Read section (S07D).
