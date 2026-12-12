# S14C: Template variants, skill groups and item media

Wave 9. Model class: low-budget implementer (session builder rules and render additions). Size: M. Slice: 14.

## 1. Goal

Three additions to the item bank, the session builder and the render pipeline:

1. **Template variants.** An item can be a template with parameters. Each review gets a new variant with new parameter values. The template has one FSRS state.
2. **Skill groups.** Where the path marks practice items as one `skill` group, the session builder mixes the items of the group in one block.
3. **Item media.** An item can refer to images, image regions, audio ranges, video ranges and 3D models of the corpus. The web interface shows them with the item.

- System requirements delivered: `SYS_STUDY_ItemVariants`, `SYS_STUDY_SkillInterleave`, `SYS_STUDY_ItemMedia`.
- Acceptance scenarios moved forward: `VAL_STUDY_PracticeWithFeedback`.

## 2. Depends on

| Step | What it gives |
|---|---|
| S07B | The session builder (`organon/engine/session_builder.py`), prepared sessions, `get_today`, `submit_input`, the group block rule for `confusable` groups, `input.variant_json` |
| S07C | The render pipeline module `organon/web/static/js/render.js` |
| S07D | Today and the item view `#/item/<item_id>`, used by the browser VALs |
| S14A (optional for the VALs) | `numeric@1`, used by the template VAL |

Note: the roadmap table lists S07B and S07C. The browser VALs need S07D, and the template VAL uses `numeric@1` of S14A; so this step starts after S07D and S14A merge. Both are in earlier waves.

## 3. Architecture slice

Components: `CMP_ItemBank`, `CMP_SessionBuilder`, `CMP_Scheduler`, `CMP_RenderPipeline`, `CMP_BuiltinItemTypes`.
Read first: [learning-engine.md §2 and §5](../../architecture/learning-engine.md), [web-interface.md §3](../../architecture/web-interface.md#3-rendering), [data-model.md §2.2 and §2.3](../../architecture/data-model.md), the [README §8.1 interface ledger](../README.md#81-interface-ledger).

### 3.1 Template variants

`add_items` accepts an optional item field `template` (this step adds it to the S06B input model):

```json
{"template": {"params": {
  "a": {"kind": "int", "min": 2, "max": 9},
  "b": {"kind": "int", "min": 2, "max": 9},
  "unit": {"kind": "choice", "values": ["m", "km"]},
  "r": {"kind": "float", "min": 0.5, "max": 2.5, "step": 0.5}
}}}
```

| Module | Interface and rule |
|---|---|
| `organon/items/variants.py` | `make_params(template: dict, seed: str) -> dict`: deterministic values from `random.Random(seed)`; `kind` `int` (inclusive range), `float` (range with `step`), `choice` (one of `values`) |
| same | `render_variant(obj: dict, params: dict) -> dict`: returns a new object. In each string, `{{name}}` becomes the value, and `{{= expr}}` becomes the value of `expr`, an arithmetic expression over the params (numbers, `+ - * / ** ( )`, `round(x, n)`), evaluated by an `ast` walk that allows only these nodes. Any other node raises `TemplateError`. A string that is only `{{= expr}}` becomes a number, not a string |
| same | `new_variant(item_id: str, review_no: int, template: dict, previous: dict or None) -> dict`: seed = `f"{item_id}:{review_no}"`; when the params equal `previous`, it tries the seeds `":1"` to `":9"` after it, so each review has new values when the parameter space allows it |
| `organon/engine/session_builder.py` | For each template item in a prepared session: `review_no` = count of the inputs of the item + 1; `previous` = the `variant_json` of its last input. It stores `variant` in the session item and renders `body` with it. The answer is rendered with the same params only on the server, at grade time |
| `organon/engine/grade/service` (S07B) | At `submit_input`, it reads the variant of the session item, stores it in `input.variant_json`, renders the answer with it, then grades |
| `add_items` | Validates the template: each `{{name}}` has a param; `render_variant` with `make_params(template, "check")` gives a body and an answer valid against the schemas of the item type; else `schema_violation` with the field `items[i].template` |

The schedule (`SYS_STUDY_ItemVariants`): one `item_schedule` row per item id, also for a template. The variant never makes a new item.

### 3.2 Skill groups

The path document has `groups: [{"group_id", "kind": "skill", "member_kind": "item", "members": [item ids]}]` (S06A schema). The session builder rule (`organon/engine/interleave.py::mix_block(items: list[SessionItem], key: Callable) -> list[SessionItem]`, a pure function):

1. Take the items of the session that belong to the group, in scheduler order.
2. Put them in one contiguous block, at the place of the first of them.
3. Inside the block, order them round-robin by unit (`key` = `unit_id`): the first item of unit A, the first of unit B, the second of unit A, and so on. Two adjacent items have different units whenever the counts allow it (`SYS_STUDY_SkillInterleave`).
4. Items outside the group keep the scheduler order.

S07B uses the same function for `confusable` groups; this step moves the S07B code onto `mix_block` when it is not already the same.

### 3.3 Item media

`add_items` accepts `media: [media_ref]` (1 to 10 entries) on each item:

| `kind` | Fields | Shown as |
|---|---|---|
| `image` | `source_id`, `file`, `alt` | `<img>` with `alt` |
| `image_region` | `source_id`, `file`, `region: [x0, y0, x1, y1]` (0 to 1), `alt` | The image with the region outlined; a "zoom" button shows the region only |
| `audio_range` | `source_id`, `start_s`, `end_s` | `<audio>` that plays from `start_s` and stops at `end_s` |
| `video_range` | `source_id`, `start_s`, `end_s` | `<video playsinline>` with the same rule |
| `model3d` | `source_id`, `file` (`.glb` or `.gltf`), `alt` | `<model-viewer camera-controls touch-action="pan-y">` with `alt` |

Rules:

1. `add_items` checks each reference: the source exists; `file` is under the subject `files/`; for ranges, `0 <= start_s < end_s <=` the source duration. A failed check gives `schema_violation` on `items[i].media[j]`.
2. `get_today` and `get_session` return `media` with a `url` per entry: `/media/<subject_id>/<file>`, and for ranges the URL of the raw file with `#t=<start>,<end>`.
3. `organon/web/static/js/render-media.js` exports `renderMedia(container, media)`. The item view of S07D calls it above the frame of the item. Media are part of the page, not of the frame. Each media element has `data-testid="media-<kind>-<j>"`.
4. The range player stops at `end_s` (a `timeupdate` listener), and a "Replay" button starts again at `start_s`.
5. Wide media keep the page at 360 pixels: images and models use `max-width: 100%`; `model-viewer` gets `height: min(60vh, 360px)`.
6. `model-viewer` 4.4.0 is a file in `organon/web/static/vendor/model-viewer/` with its license; it loads only when an item has a `model3d` entry.

Fixtures: `tools/fixtures/build_box_glb.py` writes `tests/fixtures/media/box.glb`, a cube of 8 vertices and 12 triangles, glTF 2.0 binary, written from code (no third-party asset). The file and its SHA-256 are committed.

### 3.4 Must not change

The FSRS code of S07A, the shapes of `get_today` and `submit_input` (only add the fields `variant` and `media[].url`), the plugins, `tools/verify/`, `tests/fixtures/corpus/`, `pscpp/`, `testes/`.

## 4. Frameworks and libraries

model-viewer 4.4.0 (vendored). Python standard library (`random`, `ast`, `struct` for the glb builder). Uses fsrs 6.3.4 through S07A.

## 5. Files to create or change

```text
organon/items/variants.py
organon/engine/interleave.py
organon/engine/session_builder.py            template variants and skill blocks
organon/items/bank.py                        template and media validation in add_items (S06B module)
organon/web/static/js/render-media.js
organon/web/static/vendor/model-viewer/model-viewer.min.js  LICENSE
tools/fixtures/build_box_glb.py
tests/fixtures/media/box.glb  tests/fixtures/media/MANIFEST.sha256
tests/unit/items/test_variants.py
tests/unit/engine/test_interleave.py
tests/integration/test_variants_session.py
tests/integration/test_item_media.py
tests/e2e/test_item_media_view.py
```

## 6. Tests to write first

| Test | Proves |
|---|---|
| `test_variants.py::test_same_seed_same_params` | The same seed gives the same values |
| `test_variants.py::test_new_values_each_review` | `new_variant` for review 1 and review 2 gives different params |
| `test_variants.py::test_expression_evaluated` | `"{{= a*b}}"` with a=3, b=4 gives the number 12 |
| `test_variants.py::test_unsafe_expression_rejected` | `"{{= __import__('os')}}"` raises `TemplateError` |
| `test_interleave.py::test_round_robin_by_unit` | Items `A1 A2 A3 B1 B2` give `A1 B1 A2 B2 A3` |
| `test_interleave.py::test_other_items_keep_order` | Items outside the group stay at their places |
| `test_variants_session.py::test_one_schedule_row_for_template` | After two reviews, `item_schedule` has one row for the template, and two inputs have different `variant_json` |
| `test_variants_session.py::test_answer_rendered_with_variant` | The correct answer of the variant gets score 1.0; the answer of another variant gets 0.0 |
| `test_item_media.py::test_range_outside_duration_rejected` | `end_s` past the duration gives `schema_violation` on `items[0].media[0]` |
| `test_item_media.py::test_session_media_urls` | `get_today` gives a URL per media entry |
| `test_item_media_view.py::test_audio_range_stops_at_end` | In Chromium, the audio of 2 s to 4 s is paused at 4 s ± 0.3 |

## 7. VALs

Setup: [protocol §3](../verification-protocol.md#3-setup-from-a-clean-clone) with `STEP=S14C`, `serve.sh start`, then SEED_SUBJECT, SEED_CORPUS and SEED_PATH of [protocol §7.3](../verification-protocol.md#73-seeds). Then:

Step file correction: the runner reads only `bash` blocks, so the setup below is now in blocks.

```bash
serve.sh start
cat > "$WORK/SEED_SUBJECT.json" <<'JSON'
{"steps": [
  {"op": "create_subject", "body": {"title": "Spanish", "language": "es"}, "save": {"subject": ".subject_id"}}
]}
JSON
cat > "$WORK/SEED_CORPUS.json" <<'JSON'
{"steps": [
  {"op": "add_source", "body": {"subject_id": "${subject}", "file_path": "${PWD}/tests/fixtures/corpus/es-quijote.md", "type": "text", "language": "es", "title": "Don Quijote, capítulos 1 a 3"}, "save": {"source": ".source_id", "job": ".job_id"}},
  {"op": "get_job", "body": {"job_id": "${job}"}, "until": ".state == \"done\"", "timeout_s": 300},
  {"op": "get_outline", "body": {"subject_id": "${subject}", "source_id": "${source}"}, "expect": "[.. | objects | select(.is_leaf == true)] | length >= 3",
   "save": {"leaf1": "[.. | objects | select(.is_leaf == true)][0].unit_id", "leaf2": "[.. | objects | select(.is_leaf == true)][1].unit_id"}},
  {"op": "get_unit", "body": {"subject_id": "${subject}", "unit_id": "${leaf1}", "format": "passages"}, "save": {"p1": ".passages[0].passage_id"}},
  {"op": "get_unit", "body": {"subject_id": "${subject}", "unit_id": "${leaf2}", "format": "passages"}, "save": {"p2": ".passages[0].passage_id", "q2": ".passages[0].text[0:30]"}}
]}
JSON
cat > "$WORK/SEED_PATH.json" <<'JSON'
{"steps": [
  {"op": "put_path", "body": {"subject_id": "${subject}", "document": {
    "schema_version": 1, "id": "spanish-travel", "title": "Spanish", "goal": "travel",
    "time_target": {"valid_from": "2026-12-01", "minutes": {"mon": 30, "tue": 30, "wed": 30, "thu": 30, "fri": 30, "sat": 30, "sun": 30}},
    "units": ["${leaf1}", "${leaf2}"]}}, "save": {"path": ".path_id"}},
  {"op": "set_active_path", "body": {"subject_id": "${subject}", "path_id": "${path}"}}
]}
JSON
run_val.sh VAL_DEV_S14C_0.1 -- "apiseq.py $WORK/SEED_SUBJECT.json --vars $EVIDENCE/vars.json"
run_val.sh VAL_DEV_S14C_0.2 -- "apiseq.py $WORK/SEED_CORPUS.json --vars $EVIDENCE/vars.json"
run_val.sh VAL_DEV_S14C_0.3 -- "apiseq.py $WORK/SEED_PATH.json --vars $EVIDENCE/vars.json"
submit() { # $1 item var, $2 content JSON, $3 save name
  local S=$(jq -r .subject $EVIDENCE/vars.json) SID=$(jq -r .session $EVIDENCE/vars.json) I=$(jq -r ".$1" $EVIDENCE/vars.json)
  local CTX=$(curl -sf -X POST -H 'content-type: application/json' -d "{\"subject_id\":\"$S\",\"session_id\":\"$SID\"}" http://127.0.0.1:$ORGANON_PORT/api/v1/get_session | jq -r --arg i "$I" '[.items[] | select(.item_id == $i)][0].context // "review"')
  curl -sf -X POST -H 'content-type: application/json' -d "{\"subject_id\":\"$S\",\"session_id\":\"$SID\",\"item_id\":\"$I\",\"context\":\"$CTX\",\"content\":$2,\"started_at\":\"2026-12-07T08:01:00-03:00\",\"seconds\":12}" http://127.0.0.1:$ORGANON_PORT/api/v1/submit_input > "$EVIDENCE/$3.json"
}
export -f submit
```

```bash
cat > "$WORK/s14c-seed.json" <<JSON
{"steps": [
  {"op": "add_source", "body": {"subject_id": "\${subject}", "file_path": "$PWD/tests/fixtures/corpus/es-quijote-90s.m4a", "type": "audio", "language": "es", "title": "Audio"}, "save": {"audio_source": ".source_id", "audio_job": ".job_id"}},
  {"op": "get_job", "body": {"job_id": "\${audio_job}"}, "until": ".state == \"done\" or .state == \"failed\"", "timeout_s": 900},
  {"op": "add_source", "body": {"subject_id": "\${subject}", "file_path": "$PWD/tests/fixtures/corpus/drawing.png", "type": "text", "language": "es", "title": "Drawing"}, "save": {"img_source": ".source_id"}},
  {"op": "add_source", "body": {"subject_id": "\${subject}", "file_path": "$PWD/tests/fixtures/media/box.glb", "type": "text", "language": "es", "title": "Box"}, "save": {"glb_source": ".source_id"}},
  {"op": "list_sources", "body": {"subject_id": "\${subject}"}, "save": {"img_sha": "[.sources[] | select(.title == \"Drawing\")][0].sha256", "glb_sha": "[.sources[] | select(.title == \"Box\")][0].sha256"}},
  {"op": "add_items", "body": {"subject_id": "\${subject}", "path_id": "\${path}", "items": [
    {"type": "numeric@1", "unit_id": "\${leaf1}", "template": {"params": {"a": {"kind": "int", "min": 2, "max": 99}, "b": {"kind": "int", "min": 2, "max": 99}}},
     "body": {"prompt": "¿Cuántas leguas son {{a}} más {{b}}?", "unit": "m"}, "answer": {"value": "{{= a+b}}", "unit": "m"},
     "citations": [{"passage_id": "\${p1}", "quote": "En un lugar de la Mancha"}]},
    {"type": "flashcard@1", "unit_id": "\${leaf1}", "body": {"front": "Mire y escuche"}, "answer": {"back": "En un lugar de la Mancha"},
     "media": [
       {"kind": "image_region", "source_id": "\${img_source}", "file": "raw/\${img_sha}.png", "region": [0.0, 0.0, 0.4, 1.0], "alt": "Primera caja"},
       {"kind": "audio_range", "source_id": "\${audio_source}", "start_s": 2, "end_s": 4},
       {"kind": "model3d", "source_id": "\${glb_source}", "file": "raw/\${glb_sha}.glb", "alt": "Un cubo"}],
     "citations": [{"passage_id": "\${p1}", "quote": "En un lugar de la Mancha"}]},
    {"type": "flashcard@1", "unit_id": "\${leaf1}", "body": {"front": "A1"}, "answer": {"back": "a"}, "citations": [{"passage_id": "\${p1}", "quote": "En un lugar de la Mancha"}]},
    {"type": "flashcard@1", "unit_id": "\${leaf1}", "body": {"front": "A2"}, "answer": {"back": "a"}, "citations": [{"passage_id": "\${p1}", "quote": "de cuyo nombre no quiero acordarme"}]},
    {"type": "flashcard@1", "unit_id": "\${leaf2}", "body": {"front": "B1"}, "answer": {"back": "b"}, "citations": [{"passage_id": "\${p2}", "quote": "\${q2}"}]},
    {"type": "flashcard@1", "unit_id": "\${leaf2}", "body": {"front": "B2"}, "answer": {"back": "b"}, "citations": [{"passage_id": "\${p2}", "quote": "\${q2}"}]}
  ]}, "save": {"tpl": ".item_ids[0]", "media_item": ".item_ids[1]", "a1": ".item_ids[2]", "a2": ".item_ids[3]", "b1": ".item_ids[4]", "b2": ".item_ids[5]"}},
  {"op": "get_path", "body": {"subject_id": "\${subject}", "path_id": "\${path}"}, "save": {"doc": ".document"}}
]}
JSON
apiseq.py "$WORK/s14c-seed.json" --vars "$EVIDENCE/vars.json"
jq '{subject_id: .subject, document: (.doc + {groups: [{group_id: "g-skill", kind: "skill", member_kind: "item", members: [.a1, .a2, .b1, .b2]}]})}' "$EVIDENCE/vars.json" > "$WORK/path-v2.json"
curl -sf -X POST -H 'content-type: application/json' -d @"$WORK/path-v2.json" http://127.0.0.1:$ORGANON_PORT/api/v1/put_path > "$EVIDENCE/path-v2.json"
```

The `add_source` calls of `drawing.png` and `box.glb` end with a failed ingest job (no ingestor reads them). The raw files stay, as S03A keeps the raw file before the ingest. The audio source needs the `media` ingestor of S04A and the models of `organon setup`.

Helper (same as in S14B): `submit <item var> <content JSON> <name>` posts `submit_input` with the session context of the item and saves the response to `$EVIDENCE/<name>.json`. The setup block above defines it, copied from [S14B §7](S14B-structured-items.md#7-vals) with its `export -f submit` line.

```gherkin
Scenario: VAL_DEV_S14C_1 Each review of a template shows new values and keeps one FSRS state
  # covers: SYS_STUDY_ItemVariants
  Given a numeric template item with parameters a and b
  When the learner answers it on day 1 and on day 40
  Then the two sessions show different numbers in the prompt
  And the correct answer of each variant gets score 1.0
  And the item has exactly one item_schedule row
```

```bash
day() { printf '%s' "{\"steps\": [{\"op\": \"_test/clock\", \"body\": {\"now\": \"$1\"}}, {\"op\": \"_test/prebuild\", \"body\": {\"subject_id\": \"\${subject}\", \"path_id\": \"\${path}\"}}, {\"op\": \"get_today\", \"body\": {\"subject_id\": \"\${subject}\", \"device\": \"computer\"}, \"save\": {\"session\": \".session_id\", \"$2\": \"[.items[] | select(.item_id == \\\"\${tpl}\\\")][0].body.prompt\", \"$3\": \"[.items[] | select(.item_id == \\\"\${tpl}\\\")][0].variant\"}}]}" > "$WORK/$2.json"; apiseq.py "$WORK/$2.json" --vars "$EVIDENCE/vars.json"; }
answer() { jq -r ".$1 | (.a + .b)" "$EVIDENCE/vars.json"; }
export -f day answer
run_val.sh VAL_DEV_S14C_1.1 -- "day 2026-12-07T08:00:00-03:00 prompt1 var1 && submit tpl \"{\\\"value\\\":\\\"\$(answer var1) m\\\"}\" tpl1 && jq -e '.grade.score == 1' $EVIDENCE/tpl1.json"
run_val.sh VAL_DEV_S14C_1.2 -- "day 2027-01-16T08:00:00-03:00 prompt2 var2 && submit tpl \"{\\\"value\\\":\\\"\$(answer var2) m\\\"}\" tpl2 && jq -e '.grade.score == 1' $EVIDENCE/tpl2.json"
run_val.sh VAL_DEV_S14C_1.3 -- "jq -e '(.prompt1 != null) and (.prompt2 != null) and (.prompt1 != .prompt2) and (.var1 != .var2)' $EVIDENCE/vars.json"
run_val.sh VAL_DEV_S14C_1.4 -- "S=\$(jq -r .subject $EVIDENCE/vars.json); I=\$(jq -r .tpl $EVIDENCE/vars.json); python -c \"import sqlite3,sys; c=sqlite3.connect(sys.argv[1]); assert c.execute('select count(*) from item_schedule where item_id=?',(sys.argv[2],)).fetchone()[0]==1; assert c.execute('select count(distinct variant_json) from input where item_id=?',(sys.argv[2],)).fetchone()[0]==2\" $ORGANON_HOME/subjects/\$S/subject.sqlite \$I"
```

Pass condition: each command exits 0. Day 40 is past any interval that two answers can give, so the template is in the day-40 session as a due item.

```gherkin
Scenario: VAL_DEV_S14C_2 Items of a skill group are mixed in one block
  # covers: SYS_STUDY_SkillInterleave
  Given a skill group with two items of unit 1 and two items of unit 2
  When the session builder builds the next session
  Then the four items are adjacent and their units alternate
```

```bash
cat > "$WORK/s14c-skill.json" <<'JSON'
{"steps": [
  {"op": "_test/clock", "body": {"now": "2027-01-17T08:00:00-03:00"}},
  {"op": "_test/prebuild", "body": {"subject_id": "${subject}", "path_id": "${path}"}},
  {"op": "get_today", "body": {"subject_id": "${subject}", "device": "computer"},
   "expect": "[.items | to_entries[] | select(.value.item_id == \"${a1}\" or .value.item_id == \"${a2}\" or .value.item_id == \"${b1}\" or .value.item_id == \"${b2}\")] as $g | ($g | length == 4) and (($g | map(.key) | max) - ($g | map(.key) | min) == 3) and ([$g[].value.unit_id] | . as $u | [range(1; length) | $u[.] != $u[. - 1]] | all)"}
]}
JSON
run_val.sh VAL_DEV_S14C_2 -- "apiseq.py $WORK/s14c-skill.json --vars $EVIDENCE/vars.json"
```

Pass condition: exit 0.

```gherkin
Scenario: VAL_DEV_S14C_3 Item media show with the item on the computer and on phones
  # covers: SYS_STUDY_ItemMedia
  Given an item with an image region, an audio range of 2 s to 4 s and a 3D model
  When the learner opens the item on each profile
  Then the three media show, the audio stops at 4 s, the page fits 360 pixels and no request leaves the server
```

```bash
run_val.sh VAL_DEV_S14C_3.1 -- "browse.py --val VAL_DEV_S14C_3 --do \"goto:/#/item/$(jq -r .media_item $EVIDENCE/vars.json)\" --do 'expect-visible:[data-testid=media-image_region-0]' --do 'expect-visible:[data-testid=media-audio_range-1]' --do 'expect-visible:[data-testid=media-model3d-2]' --do 'eval:document.querySelector(\"[data-testid=media-image_region-0] img\").alt=\"Primera caja\"' --do check:fits-width --do check:touch-targets --do check:axe --do check:no-external --do check:console-clean --do shot:media"
run_val.sh VAL_DEV_S14C_3.2 -- "browse.py --val VAL_DEV_S14C_3_audio --profiles desktop,pixel7 --do \"goto:/#/item/$(jq -r .media_item $EVIDENCE/vars.json)\" --do 'eval:(async()=>{const a=document.querySelector(\"[data-testid=media-audio_range-1] audio\");a.muted=true;await a.play();await new Promise(r=>setTimeout(r,3000));return a.paused && Math.abs(a.currentTime-4)<0.3})()=true'"
```

Pass condition: both commands exit 0. Command 2 is `limit: chromium-only` because autoplay rules of WebKit block `play()` without a user gesture.

```gherkin
Scenario: VAL_DEV_S14C_4 A bad media reference or template is rejected with its field
  # covers: SYS_STUDY_ItemMedia, SYS_STUDY_ItemVariants
  Given the seeded path
  When the agent adds an item with an audio range past the end and an item with an unknown template name
  Then each gets status 422 with the field of the bad part
```

```bash
cat > "$WORK/s14c-bad.json" <<'JSON'
{"steps": [
  {"op": "add_items", "body": {"subject_id": "${subject}", "path_id": "${path}", "items": [
    {"type": "flashcard@1", "unit_id": "${leaf1}", "body": {"front": "x"}, "answer": {"back": "y"}, "media": [{"kind": "audio_range", "source_id": "${audio_source}", "start_s": 80, "end_s": 200}],
     "citations": [{"passage_id": "${p1}", "quote": "En un lugar de la Mancha"}]}]},
   "expect_status": 422, "expect": ".errors[0].field | startswith(\"items[0].media[0]\")"},
  {"op": "add_items", "body": {"subject_id": "${subject}", "path_id": "${path}", "items": [
    {"type": "numeric@1", "unit_id": "${leaf1}", "template": {"params": {"a": {"kind": "int", "min": 1, "max": 3}}}, "body": {"prompt": "{{zz}}", "unit": "m"}, "answer": {"value": "{{= a}}", "unit": "m"},
     "citations": [{"passage_id": "${p1}", "quote": "En un lugar de la Mancha"}]}]},
   "expect_status": 422, "expect": ".errors[0].field | startswith(\"items[0].template\")"}
]}
JSON
run_val.sh VAL_DEV_S14C_4 -- "apiseq.py $WORK/s14c-bad.json --vars $EVIDENCE/vars.json"
```

Pass condition: exit 0.

```gherkin
Scenario: VAL_DEV_S14C_5 The fixture and the tests pass
  # covers: SYS_STUDY_ItemVariants, SYS_STUDY_SkillInterleave, SYS_STUDY_ItemMedia
  Given the clean clone
  When the verifier checks the glb fixture and runs pytest
  Then the hash matches and no test fails
```

```bash
run_val.sh VAL_DEV_S14C_5.1 -- "cd tests/fixtures/media && sha256sum --strict -c MANIFEST.sha256"
run_val.sh VAL_DEV_S14C_5.2 -- "python -m pytest -q tests testes"
```

Pass condition: both commands exit 0.

After the last VAL: `serve.sh stop`.

## 8. Out of scope

- Variants with generated images or code; templates hold text and numbers only.
- Steps and drills (S14B), practice tasks (S14E).
- Media in renderer plugins (S15B) and figures from Docling (S15A).
