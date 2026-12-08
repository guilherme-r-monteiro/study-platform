# S02E: Item types flashcard, choice and typed-answer on the contract

Wave 4. Model class: low-budget implementer (three small plugins from the kit template). Size: M. Slice: 2.

## 1. Goal

Build the first three core item types as plugins on the item-type contract, with the same kit, checks and host as an agent plugin.
After this step each new path has `flashcard@1`, `choice@1` and `typed-answer@1` in its catalog, and the seeds of the protocol can add items of these types.

- System requirements delivered: `SYS_STUDY_ItemTypePlugin` (three item types with body, answer and input schemas, a view and a grade function), `SYS_STUDY_GraderFeedback` (each view shows the feedback, the correct answer and the source link that it gets in `show_feedback`; S07D shows the same in the item view of a session).
- Acceptance scenarios moved forward: `VAL_STUDY_SpacedReview`, `VAL_STUDY_PracticeWithFeedback` (contract part).

## 2. Depends on

| Step | What it gives |
|---|---|
| S02B | Recipes `self`, `choice`, `text` |
| S02C | Frame host, `frame-client.js`, frame checks, the test harness |
| S02D | `CORE_ITEM_TYPES`, `enable_core_types`, `register_builtins`, `get_item_types` |

## 3. Architecture slice

Components: `CMP_BuiltinItemTypes`, `CMP_GradeService` (recipe use only). Read first: [plugin-architecture.md §2 and §4.1](../../architecture/plugin-architecture.md), [learning-engine.md §2](../../architecture/learning-engine.md), `plugin-kit/contracts/item-type.md` as S02A and S02B left it, the seeds SEED_ITEMS of [protocol §7.3](../verification-protocol.md#73-seeds).

### 3.1 The three plugins

Each is a folder in `plugins/builtin/<id>/`, made with `organon plugin new --kind item-type`, version `1.0.0`, license `Apache-2.0`, `needs: {"devices": [], "services": []}`, thresholds 0.5 and 1.0.

| Id | Body schema | Answer schema | Input schema | Grade | Self-rated |
|---|---|---|---|---|---|
| `flashcard` | `{"front": str (Markdown, 1 to 2000)}`, `required: ["front"]` | `{"back": str (Markdown, 1 to 4000)}` | `{"rating": 1 to 4}` | recipe `self` | yes |
| `choice` | `{"prompt": str, "options": [str] (2 to 10), "multiple"?: bool}` | `{"correct": [index] (1 or more, unique, each below the option count)}` | `{"selected": [index]}` | recipe `choice` | no |
| `typed-answer` | `{"prompt": str}` | `{"accepted": [str] (1 or more)}`, params `{"ignore_accents": true}` | `{"text": str (0 to 500)}` | recipe `text` | no |

The bodies of SEED_ITEMS must be valid against these schemas. The schemas set `additionalProperties: false`.

### 3.2 Views

Each view is `frame/index.html` and `frame/main.js` with `frame-client.js`. Text is shown as plain text in this step (`textContent`); S07C adds Markdown rendering in the page, and the item view of S07D shows the rendered prompt next to the frame.

| View | Behavior | `data-testid` values |
|---|---|---|
| `flashcard` | Shows `front`. A button "Show answer" reveals `back`, which the host sends in `init.answer` for self-rated types only. Then four buttons "Again", "Hard", "Good", "Easy" send `submit` with `{"rating": 1 to 4}`. Before the reveal, `get_state` gives `{}` and the rating buttons are absent | `front`, `show-answer`, `back`, `rate-1` to `rate-4` |
| `choice` | Shows the prompt and one button per option (radio behavior, or toggle when `multiple`). "Submit" sends `{"selected": [...]}` | `prompt`, `option-<i>`, `submit` |
| `typed-answer` | Shows the prompt, one text field and "Submit" | `prompt`, `answer-input`, `submit` |

On `show_feedback` (`{"score", "rating", "feedback", "correct_answer", "source_link": {"unit_id", "url"}}`) each view shows:
- `data-testid="feedback"`: the feedback text;
- `data-testid="correct-answer"`: the correct answer (for `choice`, the option texts of `correct`; the selected wrong options get `aria-invalid="true"`);
- `data-testid="source-link"`: a link with the text "Source" whose `href` is `source_link.url`; the frame sends no navigation, so the link has `target="_top"` only when the host allows it; in this step the link is shown as text and the host page owns the navigation (S07D).

Every button is at least 44 × 44 CSS pixels; each view fits 360 CSS pixels; each control has an accessible name.

### 3.3 Session rule for self-rated types

For a self-rated item type, the host sends the answer in `init.answer`, and the view hides it until the learner taps "Show answer" (`SYS_STUDY_RecallFirst`). For other types the answer never reaches the frame before `show_feedback`. S07B puts `answer` in the session item of self-rated types only. This step writes the rule in `plugin-kit/contracts/item-type.md`.

### 3.4 Platform connection

- `organon/plugins/core.py`: `CORE_ITEM_TYPES = ("flashcard", "choice", "typed-answer")`; `enable_core_types` inserts their `path_plugin` rows with major 1.
- `register_builtins` registers them at start with `origin = builtin`, `state = confirmed`.

### 3.5 Fixtures of each plugin

| Plugin | `fixtures/bodies/` | `fixtures/grade/` (each with `expected_score` and `expected_feedback` where useful) |
|---|---|---|
| `flashcard` | 2 bodies (one in Spanish with accents) | ratings 1, 2, 3, 4 → 0, 1/3, 2/3, 1 |
| `choice` | single and multiple | right single 1; wrong single 0; multiple with one hit of two and no wrong pick 0.5; multiple with one hit and one wrong pick 0 |
| `typed-answer` | 2 bodies | exact 1; accent and case difference 1; wrong 0; empty 0 |

### 3.6 Harness additions

This step extends the test harness of S02C (`/_test/harness`, test mode only):

| Parameter | Effect |
|---|---|
| `fixture` | Relative to `dir`, or an absolute path of a JSON file |
| `answer` | URL-encoded JSON; sent as `init.answer` |
| `mode=feedback` | Waits for `submit`, writes the input to `harness-output`, sends the fixed `show_feedback` of VAL_DEV_S02E_4, and sets `harness-status` to `feedback-shown` after the next `resize` |

### 3.7 Must not change

`organon/kit/`, `organon/engine/grade/` (use only), `organon/plugins/` other than `core.py`, the harness other than §3.6, `plugin-kit/contracts/*.schema.json`, `pscpp/`, `testes/`, `tools/verify/`, `tests/fixtures/corpus/`.

## 4. Frameworks and libraries

No new package. Playwright 1.65.3 runs the kit frame checks.

## 5. Files to create or change

```text
plugins/builtin/flashcard/     plugin.json  schemas/{body,answer,input}.schema.json  frame/{index.html,main.js,frame-client.js,style.css}  fixtures/  README.md
plugins/builtin/choice/        same layout
plugins/builtin/typed-answer/  same layout
organon/plugins/core.py
organon/ops/testing.py  organon/web/static/test/harness.html   the additions of §3.6
plugin-kit/contracts/item-type.md            the self-rated rule of §3.3
tests/integration/test_builtin_item_types.py
tests/e2e/test_builtin_views.py
```

## 6. Tests to write first

| Test | Proves |
|---|---|
| `test_builtin_item_types.py::test_each_builtin_passes_kit_check[<id>]` | `run_checks` on each folder gives `passed: true` and no `skipped` check |
| `test_builtin_item_types.py::test_new_path_lists_core_types` | `_test/create_path_row` then `get_item_types` lists the three types |
| `test_builtin_item_types.py::test_seed_bodies_are_valid` | The bodies and answers of SEED_ITEMS are valid against the schemas |
| `test_builtin_views.py::test_flashcard_hides_back_until_reveal` | `back` and `rate-*` are hidden before `show-answer` |
| `test_builtin_views.py::test_choice_submit_sends_selected` | Tapping option 2 and Submit sends `{"selected": [2]}` |
| `test_builtin_views.py::test_feedback_shown_in_place` | After `show_feedback`, `feedback`, `correct-answer` and `source-link` are visible |

## 7. VALs

Setup: [protocol §3](../verification-protocol.md#3-setup-from-a-clean-clone) with `STEP=S02E`, `serve.sh start`, SEED_SUBJECT, then:

```bash
printf '%s' '{"steps": [{"op": "_test/create_path_row", "body": {"subject_id": "${subject}", "path_id": "path-a", "title": "Path A"}}]}' > "$WORK/seed_path_row.json"
apiseq.py "$WORK/seed_path_row.json" --vars "$EVIDENCE/vars.json"
export SUBJECT=$(jq -r .subject "$EVIDENCE/vars.json")
mkdir -p "$WORK/fx"
echo '{"front": "¿Dónde vivía el hidalgo?"}' > "$WORK/fx/fc-body.json"
echo '{"prompt": "¿Cuándo vivía el hidalgo?", "options": ["Hace mucho tiempo", "No hace mucho tiempo", "En el futuro"]}' > "$WORK/fx/ch-body.json"
echo '{"prompt": "Complete: En un lugar de la ..."}' > "$WORK/fx/ta-body.json"
```

```gherkin
Scenario: VAL_DEV_S02E_1 The three core item types pass the kit check offline
  # covers: SYS_STUDY_ItemTypePlugin
  Given the built-in plugin folders
  When the verifier checks each with the network off where the host allows it
  Then each report passes with no skipped check
```

```bash
if unshare -rn true 2>/dev/null; then export NET="unshare -rn"; else export NET=""; fi
run_val.sh VAL_DEV_S02E_1 -- "for p in flashcard choice typed-answer; do \$NET organon plugin check plugins/builtin/\$p --report $EVIDENCE/\$p.json > /dev/null && jq -e '.passed and ([.checks[] | select(.status != \"passed\")] | length == 0)' $EVIDENCE/\$p.json || exit 1; done"
```

Pass condition: exit 0. The command writes `check-report.json` in no repository folder because `--report` points to the evidence folder.

```gherkin
Scenario: VAL_DEV_S02E_2 A new path has the three core types in its catalog with their schemas
  # covers: SYS_STUDY_ItemTypePlugin
  Given a path row
  When the agent reads the item-type catalog
  Then flashcard@1, choice@1 and typed-answer@1 are listed, confirmed, with grade recipes self, choice and text
```

```bash
run_val.sh VAL_DEV_S02E_2 -- "curl -sf -X POST -H 'content-type: application/json' -d '{\"subject_id\": \"$SUBJECT\", \"path_id\": \"path-a\"}' http://127.0.0.1:$ORGANON_PORT/api/v1/get_item_types | jq -e '([.item_types[] | {(.type): .grade.recipe}] | add) as \$m | \$m[\"flashcard@1\"] == \"self\" and \$m[\"choice@1\"] == \"choice\" and \$m[\"typed-answer@1\"] == \"text\" and ([.item_types[] | select(.type == \"flashcard@1\") | .self_rated] == [true])'"
```

Pass condition: exit 0.

```gherkin
Scenario: VAL_DEV_S02E_3 The flashcard asks for recall before it shows the answer, on each profile with touch
  # covers: SYS_STUDY_ItemTypePlugin
  Given a flashcard body in the harness of the platform
  When the learner taps Show answer and then Good
  Then the back is hidden before the tap, visible after it, and the submitted input is rating 3
```

```bash
run_val.sh VAL_DEV_S02E_3 -- "browse.py --val VAL_DEV_S02E_3 --do \"goto:/_test/harness?dir=$PWD/plugins/builtin/flashcard&fixture=$WORK/fx/fc-body.json&mode=frame&answer=%7B%22back%22%3A%22En%20un%20lugar%20de%20la%20Mancha%22%7D\" --do 'expect-text:[data-testid=harness-status]=ready' --do 'shot:front' --do 'eval:document.querySelector(\"[data-testid=harness-output]\").textContent.includes(\"Mancha\")=false' --do 'frame:iframe' --do 'check:fits-width' --do 'check:touch-targets' --do 'tap:[data-testid=show-answer]' --do 'tap:[data-testid=rate-3]' --do 'check:fits-width' --do 'check:touch-targets' --do 'frame:main' --do 'check:fits-width' --do 'check:touch-targets' --do 'check:no-external' --do 'check:console-clean' --do 'check:axe'"
run_val.sh VAL_DEV_S02E_3.2 -- python - <<'PY'
import os
from playwright.sync_api import expect, sync_playwright
port, work, repo = os.environ["ORGANON_PORT"], os.environ["WORK"], os.getcwd()
axe = open(f"{repo}/tools/verify/vendor/axe.min.js", encoding="utf-8").read()
url = (f"http://127.0.0.1:{port}/_test/harness?dir={repo}/plugins/builtin/flashcard&fixture={work}/fx/fc-body.json"
       "&mode=frame&answer=%7B%22back%22%3A%22En%20un%20lugar%20de%20la%20Mancha%22%7D")
with sync_playwright() as p:
    for name, launcher, device in [("pixel7", p.chromium, p.devices["Pixel 7"]), ("iphone14", p.webkit, p.devices["iPhone 14"]), ("desktop", p.chromium, {"viewport": {"width": 1280, "height": 800}})]:
        b = launcher.launch()
        pg = b.new_context(**device).new_page()
        pg.goto(url)
        pg.get_by_test_id("harness-status").filter(has_text="ready").wait_for()
        fr = [f for f in pg.frames if f != pg.main_frame][0]
        assert not fr.get_by_test_id("back").is_visible()
        assert fr.get_by_test_id("rate-3").count() == 0 or not fr.get_by_test_id("rate-3").is_visible()
        (fr.get_by_test_id("show-answer").tap() if device.get("has_touch") else fr.get_by_test_id("show-answer").click())
        assert "Mancha" in fr.get_by_test_id("back").inner_text()
        (fr.get_by_test_id("rate-3").tap() if device.get("has_touch") else fr.get_by_test_id("rate-3").click())
        pg.get_by_test_id("harness-output").filter(has_text='"rating"').wait_for()
        assert '"rating": 3' in pg.get_by_test_id("harness-output").inner_text().replace('"rating":3', '"rating": 3')
        for rating in range(1, 5):
            expect(fr.get_by_test_id(f"rate-{rating}")).to_be_in_viewport(ratio=0.99)
        fr.evaluate(axe)
        found = [v["id"] for v in fr.evaluate("() => axe.run().then((r) => r.violations)") if v["impact"] in ("serious", "critical")]
        assert not found, (name, found)
        pg.screenshot(path=f"{os.environ['EVIDENCE']}/VAL_DEV_S02E_3/after-{name}.png", full_page=True)
        b.close()
print("ok")
PY
```

Pass condition: each command exits 0; the last line of the second `out.txt` is `ok`. The layout and touch checks run on the harness page and inside the view. `check:axe` cannot load into the view, because the view policy blocks inline scripts. The Python commands run axe inside the view. The harness takes the extra query parameter `answer` (URL-encoded JSON) and passes it as `init.answer`; S02C defines the harness, and this step adds the parameter to it.

```gherkin
Scenario: VAL_DEV_S02E_4 Choice and typed-answer send valid inputs and show feedback in place
  # covers: SYS_STUDY_ItemTypePlugin, SYS_STUDY_GraderFeedback
  Given a choice body and a typed-answer body in the harness
  When the learner selects an option or types an answer and submits, and the host sends feedback
  Then the input is the stated JSON, and the feedback, the correct answer and the source link show in the view
```

```bash
run_val.sh VAL_DEV_S02E_4.1 -- "browse.py --val VAL_DEV_S02E_4 --do \"goto:/_test/harness?dir=$PWD/plugins/builtin/choice&fixture=$WORK/fx/ch-body.json&mode=feedback\" --do 'expect-text:[data-testid=harness-status]=ready' --do 'shot:choice' --do 'frame:iframe' --do 'check:fits-width' --do 'check:touch-targets' --do 'tap:[data-testid=option-1]' --do 'tap:[data-testid=submit]' --do 'frame:main' --do 'expect-text:[data-testid=harness-status]=feedback-shown' --do 'frame:iframe' --do 'check:fits-width' --do 'check:touch-targets' --do 'frame:main' --do 'check:fits-width' --do 'check:touch-targets' --do 'check:console-clean' --do 'check:axe'"
run_val.sh VAL_DEV_S02E_4.3 -- "browse.py --val VAL_DEV_S02E_4 --do \"goto:/_test/harness?dir=$PWD/plugins/builtin/typed-answer&fixture=$WORK/fx/ta-body.json&mode=feedback\" --do 'expect-text:[data-testid=harness-status]=ready' --do 'frame:iframe' --do 'check:fits-width' --do 'check:touch-targets' --do 'fill:[data-testid=answer-input]=mancha' --do 'tap:[data-testid=submit]' --do 'frame:main' --do 'expect-text:[data-testid=harness-status]=feedback-shown' --do 'frame:iframe' --do 'check:fits-width' --do 'check:touch-targets' --do 'frame:main' --do 'check:console-clean' --do 'check:axe'"
run_val.sh VAL_DEV_S02E_4.2 -- python - <<'PY'
import json, os
from playwright.sync_api import sync_playwright
port, work, repo, ev = os.environ["ORGANON_PORT"], os.environ["WORK"], os.getcwd(), os.environ["EVIDENCE"]
axe = open(f"{repo}/tools/verify/vendor/axe.min.js", encoding="utf-8").read()
def run(plugin, body, act, want):
    url = f"http://127.0.0.1:{port}/_test/harness?dir={repo}/plugins/builtin/{plugin}&fixture={work}/fx/{body}&mode=feedback"
    with sync_playwright() as p:
        for name, launcher, device in [("pixel7", p.chromium, p.devices["Pixel 7"]), ("iphone14", p.webkit, p.devices["iPhone 14"])]:
            b = launcher.launch()
            pg = b.new_context(**device).new_page()
            pg.goto(url)
            pg.get_by_test_id("harness-status").filter(has_text="ready").wait_for()
            fr = [f for f in pg.frames if f != pg.main_frame][0]
            act(fr)
            pg.get_by_test_id("harness-status").filter(has_text="feedback-shown").wait_for()
            got = json.loads(pg.get_by_test_id("harness-output").inner_text())
            assert got == want, (plugin, name, got)
            for t in ("feedback", "correct-answer", "source-link"):
                assert fr.get_by_test_id(t).is_visible(), (plugin, name, t)
            fr.evaluate(axe)
            found = [v["id"] for v in fr.evaluate("() => axe.run().then((r) => r.violations)") if v["impact"] in ("serious", "critical")]
            assert not found, (plugin, name, found)
            pg.screenshot(path=f"{ev}/VAL_DEV_S02E_4/{plugin}-feedback-{name}.png", full_page=True)
            b.close()
run("choice", "ch-body.json", lambda fr: (fr.get_by_test_id("option-1").tap(), fr.get_by_test_id("submit").tap()), {"selected": [1]})
run("typed-answer", "ta-body.json", lambda fr: (fr.get_by_test_id("answer-input").fill("mancha"), fr.get_by_test_id("submit").tap()), {"text": "mancha"})
print("ok")
PY
```

Pass condition: each command exits 0; the last line of the `out.txt` of `VAL_DEV_S02E_4.2` is `ok`. In `mode=feedback` the harness waits for `submit`, writes the submitted input to `harness-output`, then sends a fixed `show_feedback` (`{"score": 0, "rating": 1, "feedback": "Fixture feedback", "correct_answer": "fixture answer", "source_link": {"unit_id": "u-fixture", "url": "#/source/fixture"}}`) and sets the status `feedback-shown` when the frame sends `resize` after it.

```gherkin
Scenario: VAL_DEV_S02E_5 The tests pass
  # covers: SYS_STUDY_ItemTypePlugin
  When the verifier runs pytest
  Then no test fails
```

```bash
run_val.sh VAL_DEV_S02E_5 -- "python -m pytest -q tests testes"
```

Pass condition: exit 0. After the last VAL: `serve.sh stop`.

## 8. Out of scope

- Items, sessions and the item view of a session (S06B, S07B, S07D).
- Markdown and math in prompts (S07C, S07D).
- Other core item types: numeric and symbolic (S14A), steps, Parsons, image regions, timed drills (S14B), tool-task (S14D), code-exercise (S13B), rubric and practice tasks (S13C, S14E).
