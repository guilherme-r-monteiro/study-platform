# S10A: Heartbeats, active time and time details

Wave 8. Model class: low-budget implementer (one pure function and two operations). Size: S. Slice: 10.

## 1. Goal

Measure the active study time from heartbeats that the web interface sends while the page is visible and the learner acts, stop the count after the idle time, and give the target and the actual minutes per day.
This step is the server part. S10C makes the shell send the heartbeats and shows the time details.

- System requirements delivered: `SYS_STUDY_ActiveTime` (server rule), `SYS_STUDY_TimeDetails` (operation).
- Acceptance scenarios moved forward: `VAL_STUDY_ShortfallRestructures` (the time details part).

## 2. Depends on

| Step | What it gives |
|---|---|
| S07B | `session` table and the session of `get_today` |
| S06A (through S07B) | `time_target` rows of the path document (minutes per weekday, `valid_from`) |
| S01A (through S07B) | Clock, `_test/clock`, `param` table |

## 3. Architecture slice

Components: `CMP_TimeTracker`.
Read first: [plan-and-time.md §2](../../architecture/plan-and-time.md), [data-model.md §2.3](../../architecture/data-model.md), the [README ledger](../README.md#81-interface-ledger) (`post_activity`, `get_time_details`).

### 3.1 Modules and their public interfaces

| Module | Public interface |
|---|---|
| `organon/time/active.py` | Pure. `active_seconds(beats: Sequence[datetime], idle_seconds: int = 120) -> float`: the sum of the gaps between consecutive beats that are shorter than `idle_seconds`. `seconds_per_day(beats, idle_seconds, tz) -> dict[date, float]`: each gap counts on the local date of its later beat |
| `organon/time/targets.py` | Pure. `target_minutes(rows: list[TimeTargetRow], day: date) -> int`: the row with the latest `valid_from <= day`, minutes of the weekday of `day`; 0 when no row is valid |
| `organon/time/tracker.py` | `record(conn, path_id, session_id or None, kind, at) -> None`. Without a `session_id`, it uses the open free session of the path for that local date (`prepared_id` NULL), and makes it when it does not exist. `details(conn, path_id, start: date, end: date, idle_seconds, tz) -> list[DayTime]` |
| `organon/ops/time.py` | `post_activity`, `get_time_details` |

### 3.2 Operations

| Operation | Who | Writes | Input | Output |
|---|---|---|---|---|
| `post_activity` | W | yes | `{"subject_id", "session_id"?, "kind": "input" or "scroll" or "playback" or "frame" or "visible"}`. The path is the active path | `{"accepted": true}`. An unknown session gives 404 `unknown_session` |
| `get_time_details` | W, A | no | `{"subject_id", "path_id", "from": "YYYY-MM-DD", "to": "YYYY-MM-DD"}`; at most 366 days | `{"days": [{"day", "target_minutes", "actual_minutes"}]}`, one entry per day from `from` to `to`; `actual_minutes` = active seconds ÷ 60, rounded to one decimal |

The time of a heartbeat is `clock.now()` on the server. The idle time is the subject param `time.idle_seconds` (default 120).
The heartbeat rule of the page (each 30 s while visible and the learner acts; playback counts) is in S10C.

### 3.3 Tables (migration `1000_activity.sql`)

| Table | Columns |
|---|---|
| `activity` | `id INTEGER PRIMARY KEY`, `session_id TEXT NOT NULL REFERENCES session(id)`, `at TEXT NOT NULL`, `kind TEXT NOT NULL CHECK (kind IN ('input','scroll','playback','frame','visible'))`; index on (`session_id`, `at`) |
| `param` | Row `time.idle_seconds` = `120` |

### 3.4 Query for the verifier

The value of one day equals this computation over the rows (the VALs use it):

```sql
SELECT a.at FROM activity a JOIN session s ON s.id = a.session_id
WHERE s.path_id = :path ORDER BY a.at
```

then `active.seconds_per_day(rows, 120, tz)`, divided by 60 and rounded to one decimal.

### 3.5 Must not change

`pscpp/` (its `sessao_estudo` stays), `tools/verify/`, `tests/fixtures/corpus/`, the ledger shapes.

## 4. Frameworks and libraries

No new library. Standard library `zoneinfo` for the local zone of the clock.

## 5. Files to create or change

```text
organon/time/__init__.py  organon/time/active.py  organon/time/targets.py  organon/time/tracker.py
organon/ops/time.py  organon/store/migrations/1000_activity.sql
tests/unit/time/test_active.py  tests/unit/time/test_targets.py  tests/integration/test_time_api.py
```

## 6. Tests to write first

| Test | Proves |
|---|---|
| `test_active.py::test_gaps_below_idle_count` | Beats at 0, 30, 60 s give 60 s |
| `test_active.py::test_gap_at_or_over_idle_adds_nothing` | Beats at 0, 30, 150, 180 s give 60 s (the 120 s gap adds nothing) |
| `test_active.py::test_gap_counts_on_day_of_later_beat` | Beats at 23:59:45 and 00:00:15 give 30 s on the second day |
| `test_targets.py::test_latest_valid_row_wins` | Rows from 2026-12-01 (30) and 2026-12-10 (45) give 30 on 2026-12-09 and 45 on 2026-12-10 |
| `test_time_api.py::test_free_session_made_without_session_id` | A heartbeat without `session_id` makes one free session for the day and reuses it |
| `test_time_api.py::test_details_one_entry_per_day` | `from` 2026-12-01 to 2026-12-14 gives 14 entries |

## 7. VALs

Setup: [protocol §3](../verification-protocol.md#3-setup-from-a-clean-clone) with `STEP=S10A`. The verification script of the step runs each `bash` block of this section in order, in one shell, so the next block does the setup: it stops any server that an earlier step left running, starts the server, writes the helper `$WORK/post.sh` (the same as in [S09A](S09A-inputs-and-flags.md#7-vals)) and the seeds of [protocol §7.3](../verification-protocol.md#73-seeds), and runs SEED_SUBJECT, SEED_CORPUS and SEED_PATH (time target 30 minutes each day from 2026-12-01).

```bash
serve.sh stop
serve.sh start
cat > "$WORK/post.sh" <<'SH'
#!/usr/bin/env bash
set -euo pipefail
code=$(curl -s -o /tmp/post.$$ -w '%{http_code}' -X POST -H 'content-type: application/json' -d "$2" "http://127.0.0.1:$ORGANON_PORT/api/v1/$1")
cat /tmp/post.$$; rm -f /tmp/post.$$
test "$code" = 200
SH
chmod +x "$WORK/post.sh"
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
for s in SEED_SUBJECT SEED_CORPUS SEED_PATH; do apiseq.py "$WORK/$s.json" --vars "$EVIDENCE/vars.json"; done
```

Seed `SEED_TIME_14x15` (minimum S10A; after SEED_PATH). It sends 31 heartbeats 30 s apart (900 s) at 19:00 local on each day from 2026-12-01 to 2026-12-14. The block saves it as `$WORK/seed_time.py`; the VALs run it with `python $WORK/seed_time.py`:

```bash
cat > "$WORK/seed_time.py" <<'PY'
import json, os, httpx
v = json.load(open(os.environ["EVIDENCE"] + "/vars.json"))
base = f"http://127.0.0.1:{os.environ['ORGANON_PORT']}/api/v1/"
with httpx.Client(timeout=30) as c:
    for day in range(1, 15):
        for k in range(31):
            m, s = divmod(k * 30, 60)
            r = c.post(base + "_test/clock", json={"now": f"2026-12-{day:02d}T19:{m:02d}:{s:02d}-03:00"})
            r.raise_for_status()
            r = c.post(base + "post_activity", json={"subject_id": v["subject"], "kind": "input"})
            r.raise_for_status()
print("ok")
PY
```

```gherkin
Scenario: VAL_DEV_S10A_1 Fourteen days of 15 minutes give the target and the actual minutes per day
  # covers: SYS_STUDY_ActiveTime, SYS_STUDY_TimeDetails
  Given a path with a time target of 30 minutes per day
  And heartbeats each 30 s for 15 minutes on each of 14 days
  When the learner asks for the time details from 2026-12-01 to 2026-12-14
  Then each of the 14 days shows the target 30 and the actual 15.0
```

```bash
run_val.sh VAL_DEV_S10A_1.1 -- "python $WORK/seed_time.py"
run_val.sh VAL_DEV_S10A_1.2 -- "S=\$(jq -r .subject $EVIDENCE/vars.json); A=\$(jq -r .path $EVIDENCE/vars.json); $WORK/post.sh get_time_details \"{\\\"subject_id\\\": \\\"\$S\\\", \\\"path_id\\\": \\\"\$A\\\", \\\"from\\\": \\\"2026-12-01\\\", \\\"to\\\": \\\"2026-12-14\\\"}\" > $EVIDENCE/details.json && jq -e '(.days | length == 14) and all(.days[]; .target_minutes == 30 and .actual_minutes == 15)' $EVIDENCE/details.json"
```

Pass condition: both commands exit 0.

```gherkin
Scenario: VAL_DEV_S10A_2 A gap longer than the idle time adds no time
  # covers: SYS_STUDY_ActiveTime
  Given the 15 minutes of 2026-12-14
  When a heartbeat comes 5 minutes after the last one, as after a hidden page, and a second one 30 s later
  Then the actual minutes of 2026-12-14 are 15.5
```

```bash
run_val.sh VAL_DEV_S10A_2.1 -- "S=\$(jq -r .subject $EVIDENCE/vars.json); for t in 19:20:00 19:20:30; do $WORK/post.sh _test/clock \"{\\\"now\\\": \\\"2026-12-14T\$t-03:00\\\"}\" > /dev/null && $WORK/post.sh post_activity \"{\\\"subject_id\\\": \\\"\$S\\\", \\\"kind\\\": \\\"visible\\\"}\" > /dev/null || exit 1; done"
run_val.sh VAL_DEV_S10A_2.2 -- "S=\$(jq -r .subject $EVIDENCE/vars.json); A=\$(jq -r .path $EVIDENCE/vars.json); $WORK/post.sh get_time_details \"{\\\"subject_id\\\": \\\"\$S\\\", \\\"path_id\\\": \\\"\$A\\\", \\\"from\\\": \\\"2026-12-14\\\", \\\"to\\\": \\\"2026-12-14\\\"}\" | jq -e '.days[0].actual_minutes == 15.5'"
```

Pass condition: both commands exit 0. The 19:15 to 19:20 gap (300 s) adds nothing; the 19:20:00 to 19:20:30 gap adds 30 s.

```gherkin
Scenario: VAL_DEV_S10A_3 Each value equals a computation over the stored heartbeats
  # covers: SYS_STUDY_ActiveTime, SYS_STUDY_TimeDetails
  Given the stored heartbeats
  When the verifier computes the minutes per day from the activity rows with the rule of the step
  Then each day equals the value of get_time_details
```

```bash
run_val.sh VAL_DEV_S10A_3 -- "S=\$(jq -r .subject $EVIDENCE/vars.json); A=\$(jq -r .path $EVIDENCE/vars.json); $WORK/post.sh get_time_details \"{\\\"subject_id\\\": \\\"\$S\\\", \\\"path_id\\\": \\\"\$A\\\", \\\"from\\\": \\\"2026-12-01\\\", \\\"to\\\": \\\"2026-12-14\\\"}\" > $EVIDENCE/details2.json && python - $ORGANON_HOME/subjects/\$S/subject.sqlite \$A $EVIDENCE/details2.json <<'PY'
import collections, datetime, json, sqlite3, sys
c = sqlite3.connect(sys.argv[1])
rows = [datetime.datetime.fromisoformat(r[0]) for r in c.execute('SELECT a.at FROM activity a JOIN session s ON s.id = a.session_id WHERE s.path_id = ? ORDER BY a.at', (sys.argv[2],))]
tz = datetime.timezone(datetime.timedelta(hours=-3))
per = collections.defaultdict(float)
for a, b in zip(rows, rows[1:]):
    g = (b - a).total_seconds()
    if g < 120:
        per[b.astimezone(tz).date().isoformat()] += g
got = {d['day']: d['actual_minutes'] for d in json.load(open(sys.argv[3]))['days']}
for day, m in got.items():
    assert round(per.get(day, 0) / 60, 1) == m, (day, m, per.get(day))
print('ok')
PY"
```

Pass condition: exit 0 and the last line of `out.txt` is `ok`.

```gherkin
Scenario: VAL_DEV_S10A_4 The unit and integration tests pass
  # covers: SYS_STUDY_ActiveTime, SYS_STUDY_TimeDetails
  Given the clean clone
  When the verifier runs pytest
  Then no test fails
```

```bash
run_val.sh VAL_DEV_S10A_4 -- "python -m pytest -q tests testes"
```

Pass condition: exit 0.

After the last VAL, the next block stops the server:

```bash
serve.sh stop
```

## 8. Out of scope

- The heartbeat code of the page and the time details view (S10C).
- The use of the 14-day mean by the planner (S11A).
