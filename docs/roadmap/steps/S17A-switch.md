# S17A: Switch the main port to the new interface

Wave 13. Model class: low-budget implementer (one start file and a smoke run). Size: S. Slice: 17.

## 1. Goal

Make the switch of [migration.md §2](../../architecture/migration.md#switch) ready: one start command runs Organon on the main port 8765 and the existing server on port 8775, and the new interface links to the screens of the existing interface that are not yet ported.
The switch is reversible: one file returns the old start.
The learner runs the switch on a date that the learner chooses (decision 5 stays open). This step makes it possible; it does not change the start file of the computer of the learner by itself.
The existing subject keeps its current agenda after the switch (learner decision 4, [decision 0004](../../decisions/0004-evolve-in-place-with-views.md)).

This step also holds the **end-to-end smoke set**: the run through Today of the item types that came before the session builder (S14A, S14D), and a full phone session, as the last check before the main port changes.

- System requirements delivered: none. This is the migration constraint.
- Acceptance scenarios moved forward: `VAL_STUDY_PhoneSession` and `VAL_STUDY_SpacedReview`, run on the existing subject through the views of S01C, and `VAL_STUDY_PracticeWithFeedback` (smoke).

## 2. Depends on

Every step of waves 2 to 11 (see the [README table](../README.md#5-steps)). The ones that this step uses directly:

| Step | What it gives |
|---|---|
| S01C | The existing database registered as the subject `pscpp`, read through views; `ORGANON_LEGACY_DB` |
| S07D, S08C, S09C, S10C, S11C, S13C, S14E | The sections that the learner uses each day |
| S14A, S14D | `numeric@1`, `symbolic@1`, `tool-task@1` and the circuit board, for the smoke set |
| S08A | The private network guard; the README part on `tailscale serve --bg 8765` |

## 3. Architecture slice

Components: `CMP_Launcher`, `CMP_WebShell`. Read first: [migration.md §1, §2 "Switch"](../../architecture/migration.md), [deployment-and-access.md](../../architecture/deployment-and-access.md).

### 3.1 Start command

| Module or file | Interface and rule |
|---|---|
| `organon/cli.py` | New command `organon start-all [--port 8765] [--legacy-port 8775] [--no-browser]`. It starts the existing server as a child process (`python plataforma.py --sem-navegador` with `PSCPP_PORTA=<legacy-port>`, working folder = the repository root), waits until `http://127.0.0.1:<legacy-port>/api/info` gives 200 (limit 60 s), then runs `organon serve --port <port>` in the same process. When either server stops, it stops the other one and returns a non-zero exit code. Both bind to 127.0.0.1 |
| `organon/legacy/proxy.py` | Route `GET` and `POST` `/legacy/{path:path}` in the Organon app: forwards to `http://127.0.0.1:<legacy-port>/{path}` with httpx, with the method, the query, the body and the content type; 502 `legacy_unavailable` when the existing server does not answer. Only when `ORGANON_LEGACY_PORT` is set (the `start-all` command sets it). So the phone reaches the old screens through the one port that `tailscale serve` publishes |
| `organon/web/static/js/shell.js` | When `/api/v1/health` reports `"legacy": true`, the navigation shows "Previous interface" (`data-nav="legacy"`), a link to `/legacy/` |
| `organon/api/app.py` | `health` returns `{"status": "ok", "legacy": <bool>}` |
| `plataforma-organon.bat` | New file: `cd /d "%~dp0"` then `".venv\Scripts\organon.exe" start-all`. The learner switches by copying it over `plataforma.bat` |
| `plataforma-anterior.bat` | New file with the current content of `plataforma.bat`, byte for byte. The learner switches back by copying it over `plataforma.bat` |
| `README.md` | Part "Switch to Organon": the two copy commands for Windows (`copy /y plataforma-organon.bat plataforma.bat` and back), and the note that `tailscale serve --bg 8765` stays the same |
| `plataforma.bat` | Not changed by this step |

### 3.2 The existing subject keeps its agenda

- `start-all` and the switch do not create `unit_schedule` rows for the subject `pscpp`, and do not call `start_unit_recall` (S09B).
- Today for the subject `pscpp` shows the items of its sessions as S01C and S07B give them; the topic cycles stay in the existing interface (`/legacy/`).

### 3.3 Must not change

`plataforma.bat`, `plataforma.py`, `pscpp/`, `painel/`, `scripts/`, `testes/`, the database of the learner, `tools/verify/`, `tests/fixtures/corpus/`.

## 4. Frameworks and libraries

No new package. httpx 0.29.0 (already pinned) for the proxy.

## 5. Files to create or change

```text
organon/cli.py                       start-all
organon/legacy/proxy.py
organon/api/app.py                   health field legacy; proxy route
organon/web/static/js/shell.js       "Previous interface" link
plataforma-organon.bat  plataforma-anterior.bat  README.md
tests/integration/test_start_all.py
tests/integration/test_legacy_proxy.py
```

## 6. Tests to write first

| Test | Proves |
|---|---|
| `test_start_all.py::test_both_servers_on_loopback` | With free ports, both health routes answer, and both sockets are on 127.0.0.1 |
| `test_start_all.py::test_stop_of_one_stops_both` | Killing the child gives a non-zero exit of `start-all` within 10 s |
| `test_legacy_proxy.py::test_forwards_get_and_post` | `/legacy/api/info` equals the direct `/api/info` |
| `test_legacy_proxy.py::test_unavailable_gives_typed_error` | No legacy server gives 502 `legacy_unavailable` |
| `test_legacy_proxy.py::test_no_route_without_legacy_port` | Without `ORGANON_LEGACY_PORT`, `/legacy/x` gives 404 |
| `test_start_all.py::test_previous_start_file_unchanged` | `plataforma-anterior.bat` equals `git show HEAD:plataforma.bat` |

## 7. VALs

Setup: [protocol §3](../verification-protocol.md#3-setup-from-a-clean-clone) with `STEP=S17A` and `organon setup`. Build the fixture copy of the existing database and start both servers:

```bash
python tests/fixtures/legacy/build_legacy_db.py "$WORK/legacy.sqlite"
export ORGANON_LEGACY_DB=$WORK/legacy.sqlite PSCPP_DB=$WORK/legacy.sqlite
export SERVE_CMD="organon start-all --port $ORGANON_PORT --legacy-port 8797 --no-browser"
serve.sh start
```

`tests/fixtures/legacy/build_legacy_db.py` is the fixture builder of S01C. It never reads the real database `desempenho/desempenho.sqlite`.

```gherkin
Scenario: VAL_DEV_S17A_1 One command starts Organon and the existing server, both on the loopback address
  # covers: none (migration constraint)
  Given the fixture copy of the existing database
  When the verifier runs organon start-all
  Then Organon answers on its port, the existing server answers on the legacy port and through /legacy/, and no socket listens outside 127.0.0.1
```

```bash
run_val.sh VAL_DEV_S17A_1.1 -- "curl -sf http://127.0.0.1:$ORGANON_PORT/api/v1/health | jq -e '.status == \"ok\" and .legacy == true'"
run_val.sh VAL_DEV_S17A_1.2 -- "diff <(curl -sf http://127.0.0.1:8797/api/info | jq -S .) <(curl -sf http://127.0.0.1:$ORGANON_PORT/legacy/api/info | jq -S .)"
run_val.sh VAL_DEV_S17A_1.3 -- "ss -ltnH \"( sport = :$ORGANON_PORT or sport = :8797 )\" | awk '{print \$4}' | grep -v '^127.0.0.1:' | wc -l | grep -qx 0"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S17A_2 The switch is one copy and the way back is one copy
  # covers: none (migration constraint)
  Given the clean clone
  When the verifier compares the start files
  Then plataforma.bat is unchanged, plataforma-anterior.bat equals it, and plataforma-organon.bat runs organon start-all
```

```bash
run_val.sh VAL_DEV_S17A_2.1 -- "git diff --quiet origin/main -- plataforma.bat plataforma.py"
run_val.sh VAL_DEV_S17A_2.2 -- "cmp plataforma.bat plataforma-anterior.bat"
run_val.sh VAL_DEV_S17A_2.3 -- "grep -q 'organon.exe\" start-all' plataforma-organon.bat && grep -q 'copy /y plataforma-organon.bat plataforma.bat' README.md && grep -q 'copy /y plataforma-anterior.bat plataforma.bat' README.md"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S17A_3 The existing subject keeps its agenda
  # covers: none (migration constraint)
  Given Organon runs with the existing subject
  When the verifier reads the subject database after the start
  Then the existing subject has no unit_schedule row and the old agenda answers through /legacy/
```

```bash
run_val.sh VAL_DEV_S17A_3.1 -- "python -c \"import sqlite3,sys; c=sqlite3.connect(sys.argv[1]); t=[r[0] for r in c.execute(\\\"select name from sqlite_master where name='unit_schedule'\\\")]; assert not t or c.execute('select count(*) from unit_schedule').fetchone()[0]==0\" $WORK/legacy.sqlite"
run_val.sh VAL_DEV_S17A_3.2 -- "curl -sf http://127.0.0.1:$ORGANON_PORT/legacy/api/planejamento | jq -e 'type == \"object\" or type == \"array\"'"
```

Pass condition: both commands exit 0.

```gherkin
Scenario: VAL_DEV_S17A_4 VAL_STUDY_PhoneSession on the existing subject after the switch
  # covers: none (migration constraint); runs VAL_STUDY_PhoneSession
  Given the existing subject with its prepared sessions and no agent
  When the learner opens Today on each phone profile
  Then the first item shows in 2 s or less with the phone throttle, the sections Read, Listen, Watch and Review cards open from the navigation, and each page fits the screen
```

```bash
run_val.sh VAL_DEV_S17A_4.1 -- "S=\$(curl -sf -X POST -H 'content-type: application/json' -d '{}' http://127.0.0.1:$ORGANON_PORT/api/v1/list_subjects | jq -r '[.subjects[] | select(.subject_id == \"pscpp\")][0].subject_id'); test \"\$S\" = pscpp && curl -sf -X POST -H 'content-type: application/json' -d '{\"subject_id\":\"pscpp\",\"path_id\":\"pscpp-main\"}' http://127.0.0.1:$ORGANON_PORT/api/v1/_test/prebuild | jq -e '.prepared_ids | length == 2'"
run_val.sh VAL_DEV_S17A_4.2 -- "browse.py --val VAL_DEV_S17A_4 --profiles phone360,pixel7 --do throttle:phone --do 'goto:/#/today' --do 'expect-visible-within:[data-ready=first-item]=2000' --do check:fits-width --do check:touch-targets --do check:axe --do shot:today"
run_val.sh VAL_DEV_S17A_4.3 -- "browse.py --val VAL_DEV_S17A_4 --profiles phone360,pixel7,iphone14 --do 'goto:/#/today' --do 'tap:[data-nav=read]' --do 'expect-visible:main[data-section=read]' --do check:fits-width --do 'tap:[data-nav=listen]' --do 'expect-visible:main[data-section=listen]' --do check:fits-width --do 'tap:[data-nav=watch]' --do 'expect-visible:main[data-section=watch]' --do check:fits-width --do 'tap:[data-nav=review]' --do 'expect-visible:main[data-section=review]' --do check:fits-width --do check:no-external --do check:console-clean --do shot:sections"
```

Pass condition: each command exits 0. The existing subject id `pscpp` and its path id `pscpp-main` are the ids that S01C registers. The first-item element has `data-ready="first-item"` (S07D). Command 2 is `limit: chromium-only` for the throttle.

```gherkin
Scenario: VAL_DEV_S17A_5 VAL_STUDY_SpacedReview on the existing subject after the switch
  # covers: none (migration constraint); runs VAL_STUDY_SpacedReview
  Given a new card of the existing subject
  When the learner rates it "good" on three due dates
  Then each interval is longer than the one before
```

```bash
run_val.sh VAL_DEV_S17A_5 -- python - <<'PY'
import json, os, urllib.request
B = f"http://127.0.0.1:{os.environ['ORGANON_PORT']}/api/v1/"
def call(op, body):
    r = urllib.request.Request(B + op, json.dumps(body).encode(), {"content-type": "application/json"})
    return json.load(urllib.request.urlopen(r))
from datetime import datetime, timedelta, timezone
now = datetime(2027, 2, 1, 8, tzinfo=timezone(timedelta(hours=-3)))
call("_test/clock", {"now": now.isoformat()})
call("_test/prebuild", {"subject_id": "pscpp", "path_id": "pscpp-main"})
today = call("get_today", {"subject_id": "pscpp", "device": "computer"})
item = [i for i in today["items"] if i["type"] == "flashcard@1" or i["type"].startswith("audio-clip")][0]
dues = []
for n in range(3):
    out = call("submit_input", {"subject_id": "pscpp", "session_id": today["session_id"], "item_id": item["item_id"], "context": "review",
                                "content": {"rating": 3}, "started_at": now.isoformat(), "seconds": 5})
    hist = call("get_input_history", {"subject_id": "pscpp", "item_id": item["item_id"]})
    sched = call("get_item_schedule", {"subject_id": "pscpp", "item_id": item["item_id"]})
    due = datetime.fromisoformat(sched["due"])
    dues.append((due - now).total_seconds())
    now = due
    call("_test/clock", {"now": now.isoformat()})
    call("_test/prebuild", {"subject_id": "pscpp", "path_id": "pscpp-main"})
    today = call("get_today", {"subject_id": "pscpp", "device": "computer"})
assert dues[0] < dues[1] < dues[2], dues
print("ok", dues)
PY
```

Pass condition: exit 0 and the last line of `out.txt` starts with `ok`. `get_item_schedule` (`{"subject_id", "item_id"}` gives `{"due", "stability", "reps"}`) is the read operation of S07B. A self-rated card takes `{"rating": 3}` as its content (S02E `flashcard@1`).

```gherkin
Scenario: VAL_DEV_S17A_6 Smoke: numeric, symbolic and circuit board items run through Today; the board stays out of phone sessions
  # covers: none (migration constraint); runs VAL_STUDY_PracticeWithFeedback (practice part)
  Given a new subject with the seeds and items of numeric@1, symbolic@1 and a confirmed circuit board
  When the learner answers them through submit_input and opens the board on the desktop
  Then the grades are 1.0, the computer session has the board and the phone session does not
```

```bash
apiseq.py "$WORK/SEED_SUBJECT.json" --vars "$EVIDENCE/vars.json" && apiseq.py "$WORK/SEED_CORPUS.json" --vars "$EVIDENCE/vars.json" && apiseq.py "$WORK/SEED_PATH.json" --vars "$EVIDENCE/vars.json"
cat > "$WORK/s17a-install.json" <<JSON
{"steps": [{"op": "install_plugin", "body": {"source_path": "$PWD/plugin-kit/examples/circuit-board"}, "expect": ".state == \"awaiting_confirmation\""}]}
JSON
apiseq.py "$WORK/s17a-install.json" --vars "$EVIDENCE/vars.json"
browse.py --val VAL_DEV_S17A_6_confirm --profiles desktop --do 'goto:/#/paths/plugins' --do 'click:[data-testid=confirm-circuit-board-1.0.0]' --do 'expect-text:[data-testid=plugin-card-circuit-board-1.0.0]=confirmed'
cat > "$WORK/s17a-items.json" <<'JSON'
{"steps": [
  {"op": "enable_plugin", "body": {"subject_id": "${subject}", "path_id": "${path}", "plugin_id": "circuit-board", "major": 1}},
  {"op": "add_items", "body": {"subject_id": "${subject}", "path_id": "${path}", "items": [
    {"type": "numeric@1", "unit_id": "${leaf1}", "body": {"prompt": "Distancia", "unit": "m"}, "answer": {"value": 2500, "unit": "m"}, "citations": [{"passage_id": "${p1}", "quote": "En un lugar de la Mancha"}]},
    {"type": "symbolic@1", "unit_id": "${leaf1}", "body": {"prompt": "Desarrolle", "variables": ["x"]}, "answer": {"expression": "x**2 + 2*x + 1"}, "citations": [{"passage_id": "${p1}", "quote": "En un lugar de la Mancha"}]},
    {"type": "tool-task@1", "unit_id": "${leaf1}", "body": {"prompt": "Encienda el LED", "tool": "circuit-board@1", "start_state": {"parts": [{"id": "b1", "type": "battery", "value": "9 V", "pins": ["b1.a", "b1.b"], "x": 0, "y": 0}, {"id": "d1", "type": "led", "value": "red", "pins": ["d1.a", "d1.b"], "x": 100, "y": 0}], "wires": [], "probes": {}}},
     "answer": {"checks": [{"check": "led_lit", "part": "d1"}, {"check": "probe_in_range", "probe": "d1", "quantity": "amperes", "min": 0.005, "max": 0.020}]},
     "citations": [{"passage_id": "${p1}", "quote": "En un lugar de la Mancha"}]}]},
   "save": {"num": ".item_ids[0]", "sym": ".item_ids[1]", "tool": ".item_ids[2]"}},
  {"op": "_test/clock", "body": {"now": "2027-02-01T08:00:00-03:00"}},
  {"op": "_test/prebuild", "body": {"subject_id": "${subject}", "path_id": "${path}"}},
  {"op": "get_today", "body": {"subject_id": "${subject}", "device": "phone"}, "expect": "[.items[].item_id] | index(\"${tool}\") == null"},
  {"op": "get_today", "body": {"subject_id": "${subject}", "device": "computer"}, "save": {"session": ".session_id"}, "expect": "[.items[].item_id] | index(\"${tool}\") != null"}
]}
JSON
run_val.sh VAL_DEV_S17A_6.1 -- "apiseq.py $WORK/s17a-items.json --vars $EVIDENCE/vars.json"
run_val.sh VAL_DEV_S17A_6.2 -- "submit num '{\"value\":\"2.5 km\"}' num && submit sym '{\"expression\":\"(x+1)^2\"}' sym && submit tool \"\$(jq -c '{state: .}' plugin-kit/examples/circuit-board/fixtures/states/correct.json)\" tool && jq -s -e 'map(.grade.score) == [1, 1, 1]' $EVIDENCE/num.json $EVIDENCE/sym.json $EVIDENCE/tool.json"
run_val.sh VAL_DEV_S17A_6.3 -- "browse.py --val VAL_DEV_S17A_6 --profiles desktop --do \"goto:/#/item/$(jq -r .tool $EVIDENCE/vars.json)\" --do 'frame:iframe' --do 'expect-visible:[data-testid=pin-b1.a]' --do 'frame:main' --do check:axe --do check:no-external --do check:console-clean --do shot:board"
```

Pass condition: each command exits 0. `$WORK/SEED_*.json` are the seeds of [protocol §7.3](../verification-protocol.md#73-seeds), saved by the verifier. The helper `submit` is the one of [S14B §7](S14B-structured-items.md#7-vals). The `correct.json` state of the circuit board uses the same part ids `b1` and `d1` as the start state.

```gherkin
Scenario: VAL_DEV_S17A_7 The tests pass
  # covers: none (migration constraint)
  Given the clean clone
  When the verifier runs pytest
  Then no test fails
```

```bash
run_val.sh VAL_DEV_S17A_7 -- "python -m pytest -q tests testes"
```

Pass condition: exit 0.

After the last VAL: `serve.sh stop`.

## 8. Out of scope

- The date of the switch and the copy of `plataforma-organon.bat` over `plataforma.bat` on the computer of the learner: the learner does it (decision 5 is open).
- The move of the existing subject to the FSRS unit recall: the learner asks for it in the web interface (S09B).
- Phase C, the copy of the tables (S17B).
