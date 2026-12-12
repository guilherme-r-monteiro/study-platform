# S11B: FSRS parameter fit per subject

Wave 8. Model class: low-budget implementer (one job around the fsrs optimizer). Size: S. Slice: 11.

## 1. Goal

When a subject has the configured minimum number of reviews, fit its FSRS parameters from its review history, and fit them again after the configured period.
The optimizer needs PyTorch. PyTorch installs only when a subject needs it, as the optional extra `optimizer` ([decision 0024](../../decisions/0024-large-packages-on-demand.md)). Without it, the subject keeps the default parameters, and the platform stores the reason.

- System requirements delivered: `SYS_STUDY_SubjectParameters`.
- Acceptance scenarios moved forward: none directly; it improves `VAL_STUDY_SpacedReview` and the planner of `VAL_STUDY_ShortfallRestructures`.

## 2. Depends on

| Step | What it gives |
|---|---|
| S07A | `organon/engine/scheduler.py`; `item_schedule.fsrs_json` (`Card.to_dict()` of fsrs 6.3.4); the scheduler reads its parameters with `current_parameters(conn)` |
| S01A (through S07A) | Job runner, `param` table, `pyproject.toml` with the empty extra `optimizer` |

The VALs also use `add_items`, `get_today` and `submit_input` (S06B, S07B). They are merged before this step runs its VALs in the wave order; if they are not, the verifier runs the VALs of this step after S07B merges.

## 3. Architecture slice

Components: `CMP_Scheduler` (parameters), `CMP_JobRunner`.
Read first: [learning-engine.md §2 (Parameters)](../../architecture/learning-engine.md), [decision 0020](../../decisions/0020-fsrs-for-items-and-units.md), [decision 0024](../../decisions/0024-large-packages-on-demand.md), [data-model.md §2.3](../../architecture/data-model.md) (`fsrs_params`).

### 3.1 Modules and their public interfaces

| Module | Public interface |
|---|---|
| `organon/engine/params.py` | `current_parameters(conn) -> tuple[list[float], Literal["default", "fitted"]]`: the newest `fsrs_params` row, else `fsrs.Scheduler().parameters`. `review_logs(conn) -> list[fsrs.ReviewLog]`: one log per input with `context IN ('review','test')` and a non-agent grade, in time order; `card_id` is a stable integer per item (the rank of the item id in sorted order); the rating is the grade rating; `review_datetime` is `input.started_at`; `review_duration` is `seconds × 1000` |
| `organon/engine/param_fit.py` | `optimizer_available() -> bool` (an `import` of `fsrs.optimizer` and `torch` inside `try`). `fit(conn, now) -> FitResult`. `FitResult(source: Literal["fitted", "default"], params, review_count, reason: Literal["optimizer_not_installed", "too_few_reviews"] or None)`. It writes one `fsrs_params` row only when it fits |
| `organon/jobs/param_jobs.py` | Job kind `fit_params`. The job runner checks each hour (and at start) each subject: when `review_count >= fsrs.min_reviews` and the newest fit is older than `fsrs.refit_days` days (or absent), it submits one `fit_params` job |
| `organon/ops/params.py` | `fit_parameters`, `get_fsrs_params` |

### 3.2 Operations

| Operation | Who | Writes | Input | Output |
|---|---|---|---|---|
| `fit_parameters` | A, W | yes | `{"subject_id"}` | `{"job_id"}`; the job result is the `FitResult` as JSON |
| `get_fsrs_params` | A, W | no | `{"subject_id"}` | `{"params": [21 numbers], "source": "default" or "fitted", "fitted_at": str or null, "review_count": n, "note": null or {"reason": "optimizer_not_installed" or "too_few_reviews", "review_count": n, "min_reviews": n, "install_command": "pip install -e \".[optimizer]\"" or null}}` |

The note is the newest job result that did not fit, stored in `param` key `fsrs.fit_note`, and removed by the next successful fit. S11A shows it in the Plan section (`param_note` of `get_roadmap`).

### 3.3 Tables and params (migration `1110_fsrs_params.sql`)

| Table | Columns |
|---|---|
| `fsrs_params` | `id INTEGER PRIMARY KEY`, `params_json TEXT NOT NULL`, `fitted_at TEXT NOT NULL`, `review_count INTEGER NOT NULL` |
| `param` | `fsrs.min_reviews` = `1000`, `fsrs.refit_days` = `30`, `fsrs.fit_note` (absent until a job does not fit) |

### 3.4 Packaging

The extra `optimizer` in `pyproject.toml` becomes `["fsrs[optimizer]==6.3.4"]`. The default install stays without PyTorch: `VAL_DEV_S01A_1` keeps passing.

### 3.5 Must not change

`pscpp/revisao.py` and the existing cards, the review rules of S07A (only the parameters change), `tools/verify/`, `tests/fixtures/corpus/`.

## 4. Frameworks and libraries

fsrs 6.3.4; with the extra: `fsrs[optimizer]` 6.3.4 and the PyTorch version that it resolves.

## 5. Files to create or change

```text
organon/engine/params.py  organon/engine/param_fit.py  organon/jobs/param_jobs.py  organon/ops/params.py
organon/engine/scheduler.py (read current_parameters)
organon/store/migrations/1110_fsrs_params.sql  pyproject.toml (extra optimizer)
tests/unit/engine/test_param_fit.py  tests/integration/test_param_fit_job.py
```

## 6. Tests to write first

| Test | Proves |
|---|---|
| `test_param_fit.py::test_too_few_reviews_keeps_defaults` | 999 logs give `default` and `too_few_reviews`; no `fsrs_params` row |
| `test_param_fit.py::test_missing_optimizer_keeps_defaults` | With `optimizer_available` patched to false and 1,000 logs: `default`, `optimizer_not_installed`, the review count |
| `test_param_fit.py::test_agent_grades_and_pretests_are_not_logs` | Agent grades and pretest inputs give no review log |
| `test_param_fit.py::test_card_ids_are_stable` | The same items give the same integer ids in two calls |
| `test_param_fit_job.py::test_job_submitted_when_due` | With 1,000 reviews and no fit, the hourly check submits one job; with a fit of 10 days ago, none |
| `test_param_fit_job.py::test_scheduler_uses_fitted_params` | After a stored row, `current_parameters` gives it with `fitted` |

## 7. VALs

Setup: [protocol §3](../verification-protocol.md#3-setup-from-a-clean-clone) with `STEP=S11B`. The verification script of the step runs each `bash` block of this section in order, in one shell, so the next block does the rest of the setup: it stops any server that an earlier step left running, starts the server, writes the helper `$WORK/post.sh` (the same as in [S09A](S09A-inputs-and-flags.md#7-vals)) and the seeds of [protocol §7.3](../verification-protocol.md#73-seeds), and runs SEED_SUBJECT, SEED_CORPUS, SEED_PATH, SEED_ITEMS and SEED_SESSION.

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
cat > "$WORK/SEED_ITEMS.json" <<'JSON'
{"steps": [
  {"op": "add_items", "body": {"subject_id": "${subject}", "path_id": "${path}", "items": [
    {"type": "flashcard@1", "unit_id": "${leaf1}", "body": {"front": "¿Dónde vivía el hidalgo?"}, "answer": {"back": "En un lugar de la Mancha"}, "citations": [{"passage_id": "${p1}", "quote": "En un lugar de la Mancha"}]},
    {"type": "flashcard@1", "unit_id": "${leaf1}", "body": {"front": "¿Qué no quiere recordar el narrador?"}, "answer": {"back": "El nombre del lugar"}, "citations": [{"passage_id": "${p1}", "quote": "de cuyo nombre no quiero acordarme"}]},
    {"type": "choice@1", "unit_id": "${leaf1}", "body": {"prompt": "¿Cuándo vivía el hidalgo?", "options": ["Hace mucho tiempo", "No hace mucho tiempo", "En el futuro"]}, "answer": {"correct": [1]}, "citations": [{"passage_id": "${p1}", "quote": "no ha mucho tiempo que vivía un hidalgo"}]},
    {"type": "typed-answer@1", "unit_id": "${leaf1}", "body": {"prompt": "Complete: En un lugar de la ..."}, "answer": {"accepted": ["Mancha"]}, "citations": [{"passage_id": "${p1}", "quote": "En un lugar de la Mancha"}]},
    {"type": "flashcard@1", "unit_id": "${leaf2}", "body": {"front": "Primeras palabras del capítulo 2"}, "answer": {"back": "${q2}"}, "citations": [{"passage_id": "${p2}", "quote": "${q2}"}]}
  ]}, "save": {"item1": ".item_ids[0]", "item3": ".item_ids[2]", "item4": ".item_ids[3]"}}
]}
JSON
cat > "$WORK/SEED_SESSION.json" <<'JSON'
{"steps": [
  {"op": "_test/clock", "body": {"now": "2026-12-07T08:00:00-03:00"}},
  {"op": "_test/prebuild", "body": {"subject_id": "${subject}", "path_id": "${path}"}, "expect": ".prepared_ids | length == 2"}
]}
JSON
for s in SEED_SUBJECT SEED_CORPUS SEED_PATH SEED_ITEMS SEED_SESSION; do apiseq.py "$WORK/$s.json" --vars "$EVIDENCE/vars.json"; done
```

Seed `SEED_REVIEWS_1000` (minimum S11B; after SEED_SESSION). It adds 50 flashcards and answers each one every second day for 40 days, in the context `test`: 1,000 reviews. The context `review` takes only the items of the session of the day, and a session holds at most 20 new items, so 1,000 answers need the context `test`; the fit counts both contexts. The block saves the script as `$WORK/seed_reviews.py`; the VALs run it with `python $WORK/seed_reviews.py`:

```bash
cat > "$WORK/seed_reviews.py" <<'PY'
import datetime, json, os, httpx
v = json.load(open(os.environ["EVIDENCE"] + "/vars.json"))
base = f"http://127.0.0.1:{os.environ['ORGANON_PORT']}/api/v1/"
S, A = v["subject"], v["path"]
with httpx.Client(timeout=60) as c:
    def post(op, body):
        r = c.post(base + op, json=body); r.raise_for_status(); return r.json()
    items = post("add_items", {"subject_id": S, "path_id": A, "items": [
        {"type": "flashcard@1", "unit_id": v["leaf1"], "body": {"front": f"Tarjeta {n}"}, "answer": {"back": "En un lugar de la Mancha"},
         "citations": [{"passage_id": v["p1"], "quote": "En un lugar de la Mancha"}]} for n in range(50)]})["item_ids"]
    start = datetime.date(2026, 10, 1)
    for d in range(0, 40, 2):
        day = start + datetime.timedelta(days=d)
        post("_test/clock", {"now": f"{day.isoformat()}T09:00:00-03:00"})
        post("_test/prebuild", {"subject_id": S, "path_id": A})
        sid = post("get_today", {"subject_id": S, "device": "computer"})["session_id"]
        for k, item in enumerate(items):
            rating = 1 if (k + d) % 7 == 0 else 3
            post("submit_input", {"subject_id": S, "session_id": sid, "item_id": item, "context": "test", "content": {"rating": rating},
                                  "started_at": f"{day.isoformat()}T09:{k // 60:02d}:{k % 60:02d}-03:00", "seconds": 5})
print("ok")
PY
```

```gherkin
Scenario: VAL_DEV_S11B_1 A subject with fewer reviews than the minimum keeps the default parameters
  # covers: SYS_STUDY_SubjectParameters
  Given the seeded path with no review
  When the verifier starts a fit
  Then the job ends with the reason too_few_reviews and the parameters stay the default
```

```bash
run_val.sh VAL_DEV_S11B_1 -- "S=\$(jq -r .subject $EVIDENCE/vars.json); $WORK/post.sh fit_parameters \"{\\\"subject_id\\\": \\\"\$S\\\"}\" > /dev/null && $WORK/post.sh _test/run_jobs '{}' > /dev/null && $WORK/post.sh get_fsrs_params \"{\\\"subject_id\\\": \\\"\$S\\\"}\" | jq -e '.source == \"default\" and .note.reason == \"too_few_reviews\" and .note.min_reviews == 1000 and (.params | length == 21)'"
```

Pass condition: exit 0.

```gherkin
Scenario: VAL_DEV_S11B_2 Without the optimizer extra, 1,000 reviews keep the defaults and store the reason
  # covers: SYS_STUDY_SubjectParameters
  Given the default install without PyTorch
  And 1,000 reviews in the subject
  When the fit runs
  Then the job result has the reason optimizer_not_installed and the review count 1000
  And the parameters are the default parameters of fsrs 6.3.4 and no fsrs_params row exists
```

```bash
run_val.sh VAL_DEV_S11B_2.1 -- "! python -c 'import torch'"
run_val.sh VAL_DEV_S11B_2.2 -- "python $WORK/seed_reviews.py"
run_val.sh VAL_DEV_S11B_2.3 -- "S=\$(jq -r .subject $EVIDENCE/vars.json); $WORK/post.sh fit_parameters \"{\\\"subject_id\\\": \\\"\$S\\\"}\" > /dev/null && $WORK/post.sh _test/run_jobs '{}' > /dev/null && $WORK/post.sh get_fsrs_params \"{\\\"subject_id\\\": \\\"\$S\\\"}\" > $EVIDENCE/params_default.json && jq -e '.source == \"default\" and .note.reason == \"optimizer_not_installed\" and .note.review_count >= 1000 and (.note.install_command | contains(\"[optimizer]\"))' $EVIDENCE/params_default.json"
run_val.sh VAL_DEV_S11B_2.4 -- "S=\$(jq -r .subject $EVIDENCE/vars.json); python -c \"import json,sqlite3,sys,fsrs; p=json.load(open(sys.argv[2]))['params']; assert [round(x,6) for x in p] == [round(x,6) for x in fsrs.Scheduler().parameters]; c=sqlite3.connect(sys.argv[1]); assert c.execute('select count(*) from fsrs_params').fetchone()[0] == 0\" $ORGANON_HOME/subjects/\$S/subject.sqlite $EVIDENCE/params_default.json"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S11B_3 With the optimizer extra, the fit runs on 1,000 reviews and the scheduler uses the result
  # covers: SYS_STUDY_SubjectParameters
  Given a second virtual environment with the extra optimizer
  And the same data home with 1,000 reviews
  When the fit runs
  Then a fsrs_params row exists with the review count, the source is fitted, the 21 values differ from the default, and the note is gone
```

```bash
serve.sh stop
run_val.sh VAL_DEV_S11B_3.1 -- "python3.12 -m venv $WORK/venv-opt && $WORK/venv-opt/bin/pip install --quiet -e \"$(git rev-parse --show-toplevel)[dev,optimizer]\" && $WORK/venv-opt/bin/python -c 'import torch'"
run_val.sh VAL_DEV_S11B_3.2 -- "SERVE_CMD=\"$WORK/venv-opt/bin/organon serve --port $ORGANON_PORT\" serve.sh start"
run_val.sh VAL_DEV_S11B_3.3 -- "S=\$(jq -r .subject $EVIDENCE/vars.json); J=\$($WORK/post.sh fit_parameters \"{\\\"subject_id\\\": \\\"\$S\\\"}\" | jq -r .job_id); $WORK/post.sh _test/run_jobs '{}' > /dev/null && $WORK/post.sh get_job \"{\\\"job_id\\\": \\\"\$J\\\"}\" | jq -e '.state == \"done\" and .result.source == \"fitted\"'"
run_val.sh VAL_DEV_S11B_3.4 -- "S=\$(jq -r .subject $EVIDENCE/vars.json); $WORK/post.sh get_fsrs_params \"{\\\"subject_id\\\": \\\"\$S\\\"}\" > $EVIDENCE/params_fit.json && jq -e '.source == \"fitted\" and .note == null and .review_count >= 1000 and (.params | length == 21) and .fitted_at != null' $EVIDENCE/params_fit.json && jq -e --slurpfile d $EVIDENCE/params_default.json '.params != \$d[0].params' $EVIDENCE/params_fit.json"
run_val.sh VAL_DEV_S11B_3.5 -- "S=\$(jq -r .subject $EVIDENCE/vars.json); python -c \"import sqlite3,sys; c=sqlite3.connect(sys.argv[1]); r=c.execute('select review_count from fsrs_params').fetchall(); assert len(r)==1 and r[0][0] >= 1000, r\" $ORGANON_HOME/subjects/\$S/subject.sqlite"
serve.sh stop
```

Pass condition: each command exits 0. The VAL is not in the regression set of other steps (limit: `step-local`), because it installs PyTorch, a large download; the verifier of S17A runs it again once.

```gherkin
Scenario: VAL_DEV_S11B_4 The unit and integration tests pass
  # covers: SYS_STUDY_SubjectParameters
  Given the clean clone without the extra
  When the verifier runs pytest
  Then no test fails
```

```bash
run_val.sh VAL_DEV_S11B_4 -- "python -m pytest -q tests testes"
```

Pass condition: exit 0.

## 8. Out of scope

- The note in the Plan section (S11A gives it in `get_roadmap`, S11C shows it).
- Parameters per path or per item type: one set per subject.
- A fit of the unit recall states with separate parameters: units use the same set.
