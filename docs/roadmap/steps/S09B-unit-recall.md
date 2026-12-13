# S09B: Unit recall: idea units, recall transcription, unit FSRS, opt-in for the existing subject

Wave 9. Model class: low-budget implementer (a pure rating map and a transcription job). Size: M. Slice: 9.

## 1. Goal

Let the learner recall a leaf unit without the text, by voice or in writing, mark the idea units that the recall holds, and get the next recall date from an FSRS state of the unit.
A spoken recall uploads after it ends and the computer transcribes it.
The existing subject keeps its current agenda until the learner asks to move it to the unit recall (learner decision of 2026-12-06, [decision 0004](../../decisions/0004-evolve-in-place-with-views.md)).

- System requirements delivered: `SYS_STUDY_AudioRecall` (upload and transcription), `SYS_STUDY_IdeaUnitRecall`, `SYS_STUDY_UnitMemoryModel`.
- Acceptance scenarios moved forward: `VAL_STUDY_InputsStoredAndCompared` (the audio recall part).

## 2. Depends on

| Step | What it gives |
|---|---|
| S09A | Input recorder rules, `get_input_history`, the flag filter |
| S04A | The transcriber: `organon/speech/transcriber.py` `transcribe(path: Path, language: str) -> list[Segment]` with `Segment(start_s, end_s, text)`, faster-whisper `small` int8 on the CPU, model files from `organon setup` |
| S07A | `organon/engine/scheduler.py` `review(...)` and `CardState` |
| S05B (through S07B) | `unit_card.idea_units_json`: a list of `{"text", "citations": [{"passage_id", "quote"}]}` |
| S01C | The existing database registered as a subject, read through views; the views over `giro_evento` and `topico_secao` |

## 3. Architecture slice

Components: `CMP_Scheduler` (unit state), `CMP_InputRecorder`, `CMP_Transcriber`, `CMP_JobRunner`.
Read first: [learning-engine.md §3](../../architecture/learning-engine.md), [speech-and-audio.md §2](../../architecture/speech-and-audio.md), [migration.md Phase B step 3](../../architecture/migration.md), [decision 0020](../../decisions/0020-fsrs-for-items-and-units.md).

### 3.1 Modules and their public interfaces

| Module | Public interface |
|---|---|
| `organon/engine/recall_rating.py` | Pure. `recall_score(marked: int, total: int) -> float` (= marked ÷ total; `total = 0` raises `ValueError`). `recall_rating(score, thresholds=(0.5, 0.75, 0.9)) -> Literal[1, 2, 3, 4]`: below 0.5 is 1, below 0.75 is 2, below 0.9 is 3, else 4 |
| `organon/engine/idea_units.py` | `idea_units(conn, unit_id) -> tuple[list[IdeaUnit], Literal["card", "passages"]]`. From the unit card when it has idea units, else one idea unit per passage of the unit (text = passage text cut to 300 characters at a word end). `IdeaUnit(index, text, passage_ids)` |
| `organon/engine/unit_recall.py` | `start(conn, unit_id, path_id, mode) -> Recall`; `attach_audio(conn, recall_id, file_path) -> str` (job id); `finish(conn, recall_id, marked: list[int], text: str or None, seconds) -> RecallResult`. `finish` writes one `input` row (kind `recall`, `context = 'review'`, `content_json = {"mode", "marked", "idea_count", "transcript", "text"}`), one `grade` row (`grader = 'self'`, `score`, `rating`), and calls `scheduler.review` for the `unit_schedule` row with the path retention and the path deadline |
| `organon/engine/unit_first_due.py` | `on_first_study(conn, path_id, unit_id, at)`: when the subject param `unit_recall.enabled` is true and the unit has no `unit_schedule` row, it inserts one with `due` = the next day at 00:00 local and an empty FSRS state. The recorder calls it after each input with a context other than `pretest` |
| `organon/engine/legacy_unit_seed.py` | `seed_from_cycles(conn) -> int`: for each row of the cycle history view with a recall value (in time order), for each unit of its topic, calls `scheduler.review` with `recall_rating(recall)` (the existing recall is a share from 0 to 1, or a percentage when it is greater than 1: then divide by 100). Returns the count of `unit_schedule` rows |
| `organon/speech/recall_jobs.py` | Job kind `transcribe_recall`, args `{"recall_id"}`, high priority (the runner takes it before queued `ingest` and `speech` jobs). It writes `recall.transcript`, `recall.transcript_state` |
| `organon/ops/recall.py` | Operations below |
| `organon/api/uploads.py` | The multipart route `POST /api/v1/upload_recall_audio` |

### 3.2 Operations

| Operation | Who | Writes | Input | Output |
|---|---|---|---|---|
| `start_recall` | W | yes | `{"subject_id", "path_id", "unit_id", "mode": "spoken" or "written"}` | `{"recall_id", "unit_id", "mode", "idea_units": [{"index", "text", "passage_ids"}], "idea_source": "card" or "passages"}` |
| `upload_recall_audio` | W | yes | Multipart form: `subject_id`, `recall_id`, `file` (media types `audio/webm`, `audio/ogg`, `audio/mp4`, `audio/wav`, `audio/x-wav`; at most 50 MB) | `{"file_id", "job_id"}`. Other media type: 422 `unsupported_media_type`; larger: 422 `file_too_large`. The file is stored at `files/inputs/recall/<recall_id>.<ext>` |
| `get_recall` | W, A | no | `{"subject_id", "recall_id"}` | `{"recall_id", "unit_id", "mode", "transcript_state": "none" or "queued" or "running" or "done" or "failed", "transcript": str or null, "idea_units": [...], "finished": bool, "input_id": str or null}` |
| `finish_recall` | W | yes | `{"subject_id", "recall_id", "marked": [index], "text"?: str, "seconds": number ≥ 0}`. Each index must exist; duplicates give 422 `duplicate_index` | `{"input_id", "score", "rating", "marked_count", "idea_count", "next_due"}`. A finished recall gives 409 `recall_finished` |
| `list_due_recalls` | W, A | no | `{"subject_id", "path_id"}` | `{"units": [{"unit_id", "title", "due"}]}`: units of the path with `due <= now`, earliest first |
| `get_unit_recall_state` | W | no | `{"subject_id"}` | `{"enabled": bool, "started_at": str or null, "legacy": bool}` |
| `start_unit_recall` | W | yes | `{"subject_id"}` | `{"seeded_units": n, "started_at"}`. When `enabled` is true already: 409 `already_started` |

`start_unit_recall` is a web operation: it refuses requests with the Tailscale identity headers (the guard of S08A) and requests without the `Origin` of the server, the same rule as `confirm_plugin`. The confirmation dialog is in the web interface (S09C). The marked idea units are the recall score: the platform never grades a recall with a model.

`get_today` (S07B) gets, in its `tasks`, one entry `{"task_kind": "unit_recall", "ref_id": "<unit_id>", "minutes": 5}` per due unit recall of the active path.

### 3.3 Tables (migration `0910_unit_recall.sql`)

| Table | Columns |
|---|---|
| `unit_schedule` | Columns of [data-model.md §2.3](../../architecture/data-model.md): `path_id`, `unit_id`, `fsrs_json`, `due`, `last_recall`, primary key (`path_id`, `unit_id`) |
| `recall` | `id TEXT PRIMARY KEY`, `path_id`, `unit_id`, `mode CHECK (mode IN ('spoken','written'))`, `started_at`, `audio_path`, `transcript_state CHECK (transcript_state IN ('none','queued','running','done','failed'))`, `transcript`, `idea_units_json`, `input_id` |
| `param` | Rows `unit_recall.enabled` (`true` for each new subject, `false` for the existing subject at its registration), `unit_recall.started_at`, `unit_recall.rating_thresholds` (`[0.5, 0.75, 0.9]`) |

For the existing subject, the `unit_schedule` and `recall` tables are new tables in its database (phase B: additive only). The cycle history comes from the read views of S01C over `giro_evento` (`topico`, `data`, `recall`) and `topico_secao` (`topico`, `secao`).

### 3.4 Rules

| Rule | Detail |
|---|---|
| Existing subject | While `unit_recall.enabled` is false: no `unit_schedule` row is written, `on_first_study` does nothing, `list_due_recalls` returns no unit, and the existing agenda of `pscpp/agenda.py` stays the only agenda |
| Opt-in | `start_unit_recall` runs `seed_from_cycles` in one transaction, then sets `unit_recall.enabled = true` and `unit_recall.started_at` |
| First recall | Due the next day after the first study of the unit |
| Deadline cap | The unit interval is capped by the deadline of the path, as for items |
| Spoken recall | The learner can mark idea units before the transcript is ready; `finish_recall` stores the transcript text when it exists at that time |

### 3.5 Must not change

`pscpp/` (the existing agenda keeps working), the legacy tables, `tools/verify/`, `tests/fixtures/corpus/`, the scheduler of S07A, the ledger shapes.

## 4. Frameworks and libraries

fsrs 6.3.4 (through S07A), faster-whisper 1.2.1 and av 16.0.1 (through S04A), python-multipart 0.0.34. No new library.

## 5. Files to create or change

```text
organon/engine/recall_rating.py  organon/engine/idea_units.py  organon/engine/unit_recall.py
organon/engine/unit_first_due.py  organon/engine/legacy_unit_seed.py
organon/speech/recall_jobs.py  organon/ops/recall.py  organon/api/uploads.py
organon/engine/recorder.py (call on_first_study)  organon/engine/session_builder.py (unit_recall tasks)
organon/store/migrations/0910_unit_recall.sql
tests/unit/engine/test_recall_rating.py  tests/unit/engine/test_idea_units.py
tests/unit/engine/test_legacy_unit_seed.py
tests/integration/test_unit_recall_api.py  tests/integration/test_recall_upload.py
```

## 6. Tests to write first

| Test | Proves |
|---|---|
| `test_recall_rating.py::test_thresholds` | Scores 0.49, 0.5, 0.74, 0.75, 0.89, 0.9, 1.0 give 1, 2, 2, 3, 3, 4, 4 |
| `test_idea_units.py::test_card_idea_units_win` | A unit with a card gives the card idea units and `card` |
| `test_idea_units.py::test_passages_without_card` | A unit without a card gives one idea unit per passage and `passages` |
| `test_unit_recall_api.py::test_finish_stores_score_and_schedules_unit` | Marking 3 of 4 gives score 0.75, rating 3, one input, one grade and a `unit_schedule` row with a later `due` |
| `test_unit_recall_api.py::test_first_due_next_day` | A review input on day D makes the unit due on D + 1 |
| `test_unit_recall_api.py::test_deadline_caps_unit_interval` | With a deadline in 3 days, `next_due` is at most the deadline |
| `test_unit_recall_api.py::test_existing_subject_gets_no_unit_rows_before_opt_in` | With `unit_recall.enabled = false`, inputs write no `unit_schedule` row |
| `test_legacy_unit_seed.py::test_seed_from_cycles_one_row_per_unit` | A fixture with 2 topics, 3 sections and 4 cycle events gives 3 rows; a recall of 85 is read as 0.85 |
| `test_recall_upload.py::test_upload_starts_transcription_job` | A WAV upload stores the file and gives a `transcribe_recall` job (with a stub transcriber) |
| `test_recall_upload.py::test_unsupported_media_type` | A `text/plain` file gives 422 `unsupported_media_type` |

## 7. VALs

Setup: [protocol §3](../verification-protocol.md#3-setup-from-a-clean-clone) with `STEP=S09B`, `organon setup` (the whisper model), `serve.sh start`, then SEED_SUBJECT, SEED_CORPUS, SEED_PATH, SEED_ITEMS, SEED_SESSION and SEED_TODAY ([S09A](S09A-inputs-and-flags.md#7-vals)), and the helper `$WORK/post.sh` of S09A.

```gherkin
Scenario: VAL_DEV_S09B_1 A unit is due for recall one day after its first study
  # covers: SYS_STUDY_UnitMemoryModel
  Given the first leaf unit has no input
  When the learner answers an item of the unit on 2026-12-07
  Then the unit is not due on 2026-12-07 and is due on 2026-12-08
```

```bash
run_val.sh VAL_DEV_S09B_1.1 -- "S=\$(jq -r .subject $EVIDENCE/vars.json); X=\$(jq -r .session $EVIDENCE/vars.json); I=\$(jq -r .item1 $EVIDENCE/vars.json); $WORK/post.sh submit_input \"{\\\"subject_id\\\": \\\"\$S\\\", \\\"session_id\\\": \\\"\$X\\\", \\\"item_id\\\": \\\"\$I\\\", \\\"context\\\": \\\"review\\\", \\\"content\\\": {\\\"rating\\\": 3}, \\\"started_at\\\": \\\"2026-12-07T08:05:00-03:00\\\", \\\"seconds\\\": 6}\" > /dev/null"
run_val.sh VAL_DEV_S09B_1.2 -- "S=\$(jq -r .subject $EVIDENCE/vars.json); A=\$(jq -r .path $EVIDENCE/vars.json); U=\$(jq -r .leaf1 $EVIDENCE/vars.json); $WORK/post.sh list_due_recalls \"{\\\"subject_id\\\": \\\"\$S\\\", \\\"path_id\\\": \\\"\$A\\\"}\" | jq -e --arg u \"\$U\" '[.units[] | select(.unit_id == \$u)] | length == 0'"
run_val.sh VAL_DEV_S09B_1.3 -- "S=\$(jq -r .subject $EVIDENCE/vars.json); A=\$(jq -r .path $EVIDENCE/vars.json); U=\$(jq -r .leaf1 $EVIDENCE/vars.json); $WORK/post.sh _test/clock '{\"now\": \"2026-12-08T08:00:00-03:00\"}' > /dev/null && $WORK/post.sh list_due_recalls \"{\\\"subject_id\\\": \\\"\$S\\\", \\\"path_id\\\": \\\"\$A\\\"}\" | jq -e --arg u \"\$U\" '[.units[] | select(.unit_id == \$u)] | length == 1'"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S09B_2 A spoken recall uploads and is transcribed on the computer
  # covers: SYS_STUDY_AudioRecall
  Given the first leaf unit is due
  When the learner starts a spoken recall and uploads a recording
  Then a transcription job ends with the state done and the recall has a non-empty transcript
```

```bash
run_val.sh VAL_DEV_S09B_2.1 -- "S=\$(jq -r .subject $EVIDENCE/vars.json); A=\$(jq -r .path $EVIDENCE/vars.json); U=\$(jq -r .leaf1 $EVIDENCE/vars.json); $WORK/post.sh start_recall \"{\\\"subject_id\\\": \\\"\$S\\\", \\\"path_id\\\": \\\"\$A\\\", \\\"unit_id\\\": \\\"\$U\\\", \\\"mode\\\": \\\"spoken\\\"}\" > $EVIDENCE/recall1.json && jq -e '.recall_id != null and (.idea_units | length >= 1) and .idea_source == \"passages\"' $EVIDENCE/recall1.json"
run_val.sh VAL_DEV_S09B_2.2 -- "S=\$(jq -r .subject $EVIDENCE/vars.json); R=\$(jq -r .recall_id $EVIDENCE/recall1.json); curl -sf -F subject_id=\$S -F recall_id=\$R -F 'file=@tests/fixtures/corpus/es-recall-6s.wav;type=audio/wav' http://127.0.0.1:$ORGANON_PORT/api/v1/upload_recall_audio > $EVIDENCE/upload1.json && jq -e '.job_id != null' $EVIDENCE/upload1.json"
printf '%s' '{"steps": [{"op": "get_job", "body": {"job_id": "${rjob}"}, "until": ".state == \"done\" or .state == \"failed\"", "timeout_s": 300, "expect": ".state == \"done\""}]}' > "$WORK/wait_rjob.json"
run_val.sh VAL_DEV_S09B_2.3 -- "jq --arg j \"\$(jq -r .job_id $EVIDENCE/upload1.json)\" '. + {rjob: \$j}' $EVIDENCE/vars.json > $EVIDENCE/vars2.json && mv $EVIDENCE/vars2.json $EVIDENCE/vars.json && apiseq.py $WORK/wait_rjob.json --vars $EVIDENCE/vars.json"
run_val.sh VAL_DEV_S09B_2.4 -- "S=\$(jq -r .subject $EVIDENCE/vars.json); R=\$(jq -r .recall_id $EVIDENCE/recall1.json); $WORK/post.sh get_recall \"{\\\"subject_id\\\": \\\"\$S\\\", \\\"recall_id\\\": \\\"\$R\\\"}\" | jq -e '.transcript_state == \"done\" and (.transcript | length > 0)'"
```

Pass condition: each command exits 0. The pass condition does not check words of the transcript, because the model output can change between CPUs.

```gherkin
Scenario: VAL_DEV_S09B_3 The marked idea units are the recall score and schedule the unit
  # covers: SYS_STUDY_IdeaUnitRecall, SYS_STUDY_UnitMemoryModel
  Given the spoken recall of VAL_DEV_S09B_2
  When the learner marks every idea unit
  Then the score is 1, the rating is 4, the input holds the transcript, and the unit is due after 2026-12-09
  When the learner recalls the second unit in writing and marks no idea unit
  Then the score is 0 and the rating is 1
```

```bash
run_val.sh VAL_DEV_S09B_3.1 -- "S=\$(jq -r .subject $EVIDENCE/vars.json); R=\$(jq -r .recall_id $EVIDENCE/recall1.json); M=\$(jq -c '[.idea_units[].index]' $EVIDENCE/recall1.json); $WORK/post.sh finish_recall \"{\\\"subject_id\\\": \\\"\$S\\\", \\\"recall_id\\\": \\\"\$R\\\", \\\"marked\\\": \$M, \\\"seconds\\\": 60}\" > $EVIDENCE/finish1.json && jq -e '.score == 1 and .rating == 4 and .marked_count == .idea_count and (.next_due > \"2026-12-09\")' $EVIDENCE/finish1.json"
run_val.sh VAL_DEV_S09B_3.2 -- "S=\$(jq -r .subject $EVIDENCE/vars.json); U=\$(jq -r .leaf1 $EVIDENCE/vars.json); $WORK/post.sh get_input_history \"{\\\"subject_id\\\": \\\"\$S\\\", \\\"unit_id\\\": \\\"\$U\\\"}\" | jq -e '[.inputs[] | select(.kind == \"recall\")] | length == 1 and (.[0].content.transcript | length > 0) and .[0].grades[0].score == 1'"
run_val.sh VAL_DEV_S09B_3.3 -- "S=\$(jq -r .subject $EVIDENCE/vars.json); A=\$(jq -r .path $EVIDENCE/vars.json); U=\$(jq -r .leaf2 $EVIDENCE/vars.json); R=\$($WORK/post.sh start_recall \"{\\\"subject_id\\\": \\\"\$S\\\", \\\"path_id\\\": \\\"\$A\\\", \\\"unit_id\\\": \\\"\$U\\\", \\\"mode\\\": \\\"written\\\"}\" | jq -r .recall_id); $WORK/post.sh finish_recall \"{\\\"subject_id\\\": \\\"\$S\\\", \\\"recall_id\\\": \\\"\$R\\\", \\\"marked\\\": [], \\\"text\\\": \\\"No recuerdo nada.\\\", \\\"seconds\\\": 30}\" | jq -e '.score == 0 and .rating == 1'"
run_val.sh VAL_DEV_S09B_3.4 -- "S=\$(jq -r .subject $EVIDENCE/vars.json); python -c \"import sqlite3,sys; c=sqlite3.connect(sys.argv[1]); n=c.execute('select count(*) from unit_schedule where last_recall is not null').fetchone()[0]; assert n == 2, n\" $ORGANON_HOME/subjects/\$S/subject.sqlite"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S09B_4 The existing subject keeps its agenda until the learner asks for unit recall
  # covers: SYS_STUDY_UnitMemoryModel
  Given a fixture copy of the existing database with 2 topics, 3 sections and 4 recorded cycles with recall
  And the server registers it as a subject at start
  Then the subject has no unit_schedule row and unit recall is not enabled
  When the learner confirms start_unit_recall from the web origin
  Then the subject has 3 unit_schedule rows and unit recall is enabled
  And a second request gives 409 already_started
```

```bash
serve.sh stop
run_val.sh VAL_DEV_S09B_4.1 -- "python - \"$WORK/legacy-s09b.sqlite\" <<'PY'
import sys
from pscpp import db
con = db.conectar(sys.argv[1])
con.execute(\"INSERT INTO biblio_arquivo(arquivo, obra) VALUES ('a.pptx', 'Obra')\")
for i in (1, 2, 3):
    con.execute('INSERT INTO biblio_secao(id, arquivo, obra, titulo, ordem) VALUES (?, ?, ?, ?, ?)', (i, 'a.pptx', 'Obra', f'Seccion {i}', i))
for t, s in ((10, 1), (10, 2), (20, 3)):
    con.execute(\"INSERT INTO topico_secao(topico, secao, origem, score) VALUES (?, ?, 'titulo', 1)\", (t, s))
for t, d, r in ((10, '2026-11-01', 0.6), (10, '2026-11-08', 0.85), (20, '2026-11-02', 70), (20, '2026-11-20', 95)):
    con.execute('INSERT INTO giro_evento(topico, data, recall) VALUES (?, ?, ?)', (t, d, r))
con.commit()
PY"
export ORGANON_LEGACY_DB=$WORK/legacy-s09b.sqlite ORGANON_HOME_MAIN=$ORGANON_HOME ORGANON_HOME=$WORK/home-legacy
run_val.sh VAL_DEV_S09B_4.2 -- "serve.sh start"
run_val.sh VAL_DEV_S09B_4.3 -- "L=\$($WORK/post.sh list_subjects '{}' | jq -r '.subjects[0].subject_id'); echo \$L > $EVIDENCE/legacy_id.txt; $WORK/post.sh get_unit_recall_state \"{\\\"subject_id\\\": \\\"\$L\\\"}\" | jq -e '.enabled == false and .legacy == true' && python -c \"import sqlite3,sys; c=sqlite3.connect(sys.argv[1]); t=c.execute(\\\"select count(*) from sqlite_master where name='unit_schedule'\\\").fetchone()[0]; n=c.execute('select count(*) from unit_schedule').fetchone()[0] if t else 0; assert n == 0, n\" $WORK/legacy-s09b.sqlite"
run_val.sh VAL_DEV_S09B_4.4 -- "L=\$(cat $EVIDENCE/legacy_id.txt); test \$(curl -s -o /dev/null -w '%{http_code}' -X POST -H 'content-type: application/json' -d \"{\\\"subject_id\\\": \\\"\$L\\\"}\" http://127.0.0.1:$ORGANON_PORT/api/v1/start_unit_recall) != 200"
run_val.sh VAL_DEV_S09B_4.5 -- "L=\$(cat $EVIDENCE/legacy_id.txt); curl -sf -X POST -H 'content-type: application/json' -H \"Origin: http://127.0.0.1:$ORGANON_PORT\" -d \"{\\\"subject_id\\\": \\\"\$L\\\"}\" http://127.0.0.1:$ORGANON_PORT/api/v1/start_unit_recall | jq -e '.seeded_units == 3' && python -c \"import sqlite3,sys; c=sqlite3.connect(sys.argv[1]); n=c.execute('select count(*) from unit_schedule').fetchone()[0]; assert n == 3, n\" $WORK/legacy-s09b.sqlite"
run_val.sh VAL_DEV_S09B_4.6 -- "L=\$(cat $EVIDENCE/legacy_id.txt); test \$(curl -s -o $EVIDENCE/again.json -w '%{http_code}' -X POST -H 'content-type: application/json' -H \"Origin: http://127.0.0.1:$ORGANON_PORT\" -d \"{\\\"subject_id\\\": \\\"\$L\\\"}\" http://127.0.0.1:$ORGANON_PORT/api/v1/start_unit_recall) = 409 && jq -e '.errors[0].code == \"already_started\"' $EVIDENCE/again.json"
serve.sh stop; unset ORGANON_LEGACY_DB; export ORGANON_HOME=$ORGANON_HOME_MAIN
```

Pass condition: each command exits 0. Command 4.1 writes a new database file, so it holds only the rows of this VAL. Command 4.4 proves that a request without the web `Origin` (as an agent sends it) does not start the unit recall. The VAL uses a new `ORGANON_HOME`, so the legacy subject is the only subject.

```gherkin
Scenario: VAL_DEV_S09B_5 The unit and integration tests pass
  # covers: SYS_STUDY_AudioRecall, SYS_STUDY_IdeaUnitRecall, SYS_STUDY_UnitMemoryModel
  Given the clean clone
  When the verifier runs pytest
  Then no test fails
```

```bash
run_val.sh VAL_DEV_S09B_5 -- "python -m pytest -q tests testes"
```

Pass condition: exit 0.

## 8. Out of scope

- The Record recall view, the recorder and the confirmation dialog of `start_unit_recall` (S09C).
- Unit recall tasks in the planner estimates (S11A).
- A grade of a recall by a model: the learner marks the idea units.
