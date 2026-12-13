# S08B: Local text-to-speech, cache and speech ahead of sessions

Wave 8. Model class: low-budget implementer (one engine class and one job). Size: M. Slice: 8.

## 1. Goal

Turn each narration text into natural speech on the computer of the learner, store it once per key, and make the speech of each prepared session before the session starts.
After this step, `put_narration` stores the text and starts a speech job, and a prepared session never holds a narration without its speech file.

- System requirements delivered: `SYS_STUDY_LocalSpeech`, `SYS_STUDY_SpeechAhead`, `SYS_STUDY_NarrationText` (the speech side; S06B stores the text).
- Acceptance scenarios moved forward: `VAL_STUDY_PhoneSession` (listen part).

## 2. Depends on

| Step | What it gives |
|---|---|
| S07B | Prepared sessions (`prepared_session`), `_test/prebuild`, the session builder that this step extends with the speech step |
| S06B (through S07B) | `put_narration` that stores the text in `narration`; path settings `voice` and `voice_language` (S06A) |
| S01A (through S07B) | Job runner, `organon setup`, `param` table, `_test/run_jobs` |

## 3. Architecture slice

Components: `CMP_Speech`, `CMP_SessionBuilder` (speech step), `CMP_JobRunner`, `CMP_ItemBank` (narration).
Read first: [speech-and-audio.md §1](../../architecture/speech-and-audio.md), [decision 0018](../../decisions/0018-local-text-to-speech.md), [learning-engine.md §5 step 6](../../architecture/learning-engine.md), [data-model.md §2.2](../../architecture/data-model.md).

### 3.1 Modules and their public interfaces

| Module | Public interface |
|---|---|
| `organon/speech/engine.py` | `class SpeechEngine(Protocol)`: `name: str`, `model_version: str`, `synthesize(text: str, voice: str, language: str) -> SpeechAudio`. `SpeechAudio(samples: numpy.ndarray[float32], sample_rate: int)`. `KokoroEngine(models_dir: Path)` on kokoro-onnx. `FakeEngine()` gives a 440 Hz tone of 0.05 s per character, for unit tests only. `load_engine(settings) -> SpeechEngine` returns `FakeEngine` only when `ORGANON_SPEECH_ENGINE=fake` |
| `organon/speech/voices.py` | `DEFAULT_VOICES: dict[str, str]` = `{"es": "ef_dora", "en": "af_heart", "pt": "pf_dora", "fr": "ff_siwis", "it": "if_sara", "hi": "hf_alpha", "ja": "jf_alpha", "zh": "zf_xiaobei"}`. `resolve_voice(path_voice: str or None, language: str) -> str`. A language without a voice raises `Invalid(code="voice_not_available")` |
| `organon/speech/text_prep.py` | `to_speech_text(markdown: str) -> str`: removes fenced code blocks and `$$...$$` blocks; keeps the inner text of inline `$...$` without backslash commands; removes Markdown marks (headings, emphasis, links keep their text, images go); folds white space |
| `organon/speech/cache.py` | `speech_key(text, voice, language, model_version) -> str` = SHA-256 hex of the four values joined with `\n`. `speech_path(subject_dir, key) -> Path` = `files/speech/<key>.m4a`. `encode_m4a(audio: SpeechAudio, dest: Path) -> float` writes AAC 64 kbit/s mono in M4A with PyAV and returns the seconds |
| `organon/speech/jobs.py` | Job kind `speech`, args `{"narration_id"}`. The handler reads the narration, prepares the text, resolves the voice, writes the file if it does not exist, and inserts or keeps the `speech_file` row. It is idempotent: a second run for the same key writes nothing |
| `organon/speech/ahead.py` | `ensure_speech(conn, runner, prepared_session_ids) -> list[str]` submits one `speech` job per narration of the items and new units in the sessions whose key has no file; returns the job ids |
| `organon/engine/session_builder.py` | Changed: after it stores the prepared sessions, it calls `ensure_speech`. The prebuild job ends only after these speech jobs end (it waits on them), so a session that exists is a session with speech |
| `organon/ops/narration.py` | Changed `put_narration`; new `get_narration`, `list_narrations` |
| `organon/setup/models.py` | `organon setup` downloads the Kokoro files into `$ORGANON_HOME/models/kokoro/` and checks the SHA-256 values that the module holds as constants |

### 3.2 Operations

| Operation | Who | Writes | Input | Output |
|---|---|---|---|---|
| `put_narration` | A | yes | `{"subject_id", "item_id"?, "unit_id"?, "text": str (1 to 20,000)}`; exactly one of `item_id` and `unit_id` | `{"narration_id", "speech_key", "job_id": str or null}`. `job_id` is null when the file of the key exists already |
| `get_narration` | A, W | no | `{"subject_id", "narration_id"}` | `{"narration_id", "item_id", "unit_id", "text", "voice", "language", "speech_key", "speech_url": str or null, "seconds": float or null, "source_link": {"unit_id", "source_id"}}` |
| `list_narrations` | W | no | `{"subject_id", "path_id", "limit"?, "cursor"?}` | `{"narrations": [get_narration output], "next_cursor"}` in the order of the path units, then item order |

`speech_url` is `/media/<subject_id>/speech/<key>.m4a`, served by the media route of [README §8](../README.md#8-api-conventions-for-every-step) with HTTP range requests and the content type `audio/mp4`.
The voice and the language come from the path of the item (or the active path for a unit narration): `path.voice` and `path.voice_language`; without them, the subject language and `DEFAULT_VOICES`.

### 3.3 Tables (migration `0810_speech.sql`, next free number)

| Table | Columns |
|---|---|
| `speech_file` | `key TEXT PRIMARY KEY`, `path TEXT NOT NULL`, `voice TEXT NOT NULL`, `language TEXT NOT NULL`, `model TEXT NOT NULL`, `seconds REAL NOT NULL`, `made_at TEXT NOT NULL` |
| `narration` | Uses the table of S06B. Adds `speech_key TEXT` if S06B did not create it |

### 3.4 Must not change

`pscpp/`, `painel/`, `scripts/`, `testes/`, `tools/verify/`, `tests/fixtures/corpus/`, the input and output shapes of `get_today`, `get_session` and `submit_input`.

## 4. Frameworks and libraries

kokoro-onnx 0.6.1, onnxruntime 1.32.0, av 16.0.1 (already pinned), numpy 2.5.5. Model files: Kokoro v1.0 ONNX model and voices file, downloaded by `organon setup` (Apache-2.0).

## 5. Files to create or change

```text
organon/speech/__init__.py  organon/speech/engine.py  organon/speech/voices.py
organon/speech/text_prep.py  organon/speech/cache.py  organon/speech/jobs.py  organon/speech/ahead.py
organon/setup/models.py                       (add the Kokoro files)
organon/engine/session_builder.py              (speech step)
organon/ops/narration.py
organon/store/migrations/0810_speech.sql
pyproject.toml                                 (kokoro-onnx, onnxruntime)
tests/unit/speech/test_text_prep.py  tests/unit/speech/test_cache.py  tests/unit/speech/test_voices.py
tests/integration/test_speech_jobs.py  tests/integration/test_speech_ahead.py
```

## 6. Tests to write first

| Test | Proves |
|---|---|
| `test_text_prep.py::test_code_and_display_math_are_left_out` | A text with a fenced block and `$$x^2$$` gives speech text without them |
| `test_text_prep.py::test_markdown_marks_are_removed` | `**hablé** [link](u)` gives `hablé link` |
| `test_cache.py::test_key_changes_with_each_input` | Each of text, voice, language and model version changes the key |
| `test_cache.py::test_encode_gives_playable_m4a` | The fake engine audio encodes to a file that PyAV opens with codec `aac` and the stated seconds within 0.1 s |
| `test_voices.py::test_path_voice_wins_over_default` | A path voice is used; without it the language default is used |
| `test_voices.py::test_unknown_language_is_a_typed_error` | `xx` raises `voice_not_available` |
| `test_speech_jobs.py::test_same_text_makes_one_file` | Two narrations with the same text and voice give one file and one `speech_file` row |
| `test_speech_jobs.py::test_put_narration_returns_null_job_when_cached` | The second `put_narration` of the same text gives `job_id` null |
| `test_speech_ahead.py::test_prebuild_ends_with_speech_for_each_narration` | With the fake engine, after prebuild each narration of the prepared sessions has a file |

All unit and integration tests use `ORGANON_SPEECH_ENGINE=fake`. Only the VALs use Kokoro.

## 7. VALs

Setup: [protocol §3](../verification-protocol.md#3-setup-from-a-clean-clone) with `STEP=S08B`, then `organon setup`, then `serve.sh start`, then SEED_SUBJECT, SEED_CORPUS, SEED_PATH, SEED_ITEMS of [protocol §7.3](../verification-protocol.md#73-seeds).

Seed `SEED_NARRATION` (minimum S08B; after SEED_ITEMS):

```json
{"steps": [
  {"op": "put_narration", "body": {"subject_id": "${subject}", "item_id": "${item1}", "text": "En un lugar de la **Mancha**, de cuyo nombre no quiero acordarme."}, "save": {"n1": ".narration_id", "job_n1": ".job_id"}},
  {"op": "put_narration", "body": {"subject_id": "${subject}", "unit_id": "${leaf2}", "text": "Capítulo dos. El hidalgo sale de su casa. $$x^2$$"}, "save": {"n2": ".narration_id"}}
]}
```

```bash
cat > "$WORK/SEED_NARRATION.json" <<'JSON'
{"steps": [
  {"op": "put_narration", "body": {"subject_id": "${subject}", "item_id": "${item1}", "text": "En un lugar de la **Mancha**, de cuyo nombre no quiero acordarme."}, "save": {"n1": ".narration_id", "job_n1": ".job_id"}},
  {"op": "put_narration", "body": {"subject_id": "${subject}", "unit_id": "${leaf2}", "text": "Capítulo dos. El hidalgo sale de su casa. $$x^2$$"}, "save": {"n2": ".narration_id"}}
]}
JSON
```

```gherkin
Scenario: VAL_DEV_S08B_1 A narration becomes local speech with no network
  # covers: SYS_STUDY_LocalSpeech, SYS_STUDY_NarrationText
  Given the platform with the Kokoro model files and the seeded path
  When the agent puts a narration for an item and the job ends
  Then the speech file is an AAC file in M4A of more than 1 s, stored under the subject folder
  And the narration keeps its text, its item and its unit
```

```bash
run_val.sh VAL_DEV_S08B_1.1 -- "apiseq.py $WORK/SEED_NARRATION.json --vars $EVIDENCE/vars.json"
run_val.sh VAL_DEV_S08B_1.2 -- "curl -sf -X POST -H 'content-type: application/json' -d '{}' http://127.0.0.1:$ORGANON_PORT/api/v1/_test/run_jobs"
run_val.sh VAL_DEV_S08B_1.3 -- "S=\$(jq -r .subject $EVIDENCE/vars.json); N=\$(jq -r .n1 $EVIDENCE/vars.json); curl -sf -X POST -H 'content-type: application/json' -d \"{\\\"subject_id\\\": \\\"\$S\\\", \\\"narration_id\\\": \\\"\$N\\\"}\" http://127.0.0.1:$ORGANON_PORT/api/v1/get_narration > $EVIDENCE/n1.json && jq -e '.speech_url != null and .seconds > 1 and .voice == \"ef_dora\" and .language == \"es\" and .source_link.unit_id != null and (.text | contains(\"Mancha\"))' $EVIDENCE/n1.json"
run_val.sh VAL_DEV_S08B_1.4 -- "S=\$(jq -r .subject $EVIDENCE/vars.json); K=\$(jq -r .speech_key $EVIDENCE/n1.json); python -c \"import av,sys; c=av.open(sys.argv[1]); a=c.streams.audio[0]; assert a.codec_context.name=='aac', a.codec_context.name; assert c.duration/1e6 > 1\" $ORGANON_HOME/subjects/\$S/files/speech/\$K.m4a"
run_val.sh VAL_DEV_S08B_1.5 -- "S=\$(jq -r .subject $EVIDENCE/vars.json); U=\$(jq -r .speech_url $EVIDENCE/n1.json); curl -s -o /dev/null -D $EVIDENCE/range.txt -H 'Range: bytes=0-99' http://127.0.0.1:$ORGANON_PORT\$U && grep -q '^HTTP/1.1 206' $EVIDENCE/range.txt && grep -qi '^content-type: audio/mp4' $EVIDENCE/range.txt"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S08B_2 The same text and voice make one file
  # covers: SYS_STUDY_LocalSpeech
  Given the narration of VAL_DEV_S08B_1
  When the agent puts the same text for another item
  Then the response has no job and the same speech key
```

```bash
run_val.sh VAL_DEV_S08B_2 -- "S=\$(jq -r .subject $EVIDENCE/vars.json); I=\$(jq -r .item3 $EVIDENCE/vars.json); K=\$(jq -r .speech_key $EVIDENCE/n1.json); curl -sf -X POST -H 'content-type: application/json' -d \"{\\\"subject_id\\\": \\\"\$S\\\", \\\"item_id\\\": \\\"\$I\\\", \\\"text\\\": \\\"En un lugar de la **Mancha**, de cuyo nombre no quiero acordarme.\\\"}\" http://127.0.0.1:$ORGANON_PORT/api/v1/put_narration | jq -e --arg k \"\$K\" '.job_id == null and .speech_key == \$k'"
```

Pass condition: exit 0.

```gherkin
Scenario: VAL_DEV_S08B_3 Each narration of the prepared sessions has its speech before the session
  # covers: SYS_STUDY_SpeechAhead
  Given a new narration whose job has not run
  When the session builder prepares the sessions of the next day
  Then the prebuild ends only when each narration in the prepared sessions has a speech file
```

```bash
run_val.sh VAL_DEV_S08B_3.1 -- "S=\$(jq -r .subject $EVIDENCE/vars.json); I=\$(jq -r .item4 $EVIDENCE/vars.json); curl -sf -X POST -H 'content-type: application/json' -d \"{\\\"subject_id\\\": \\\"\$S\\\", \\\"item_id\\\": \\\"\$I\\\", \\\"text\\\": \\\"Complete la frase: en un lugar de la Mancha.\\\"}\" http://127.0.0.1:$ORGANON_PORT/api/v1/put_narration > $EVIDENCE/n3.json && jq -e '.job_id != null' $EVIDENCE/n3.json"
run_val.sh VAL_DEV_S08B_3.2 -- "apiseq.py $WORK/SEED_SESSION.json --vars $EVIDENCE/vars.json"
run_val.sh VAL_DEV_S08B_3.3 -- "S=\$(jq -r .subject $EVIDENCE/vars.json); python - \"$ORGANON_HOME/subjects/\$S/subject.sqlite\" <<'PY'
import json, sqlite3, sys
c = sqlite3.connect(sys.argv[1])
items = set()
for (j,) in c.execute('select items_json from prepared_session'):
    items |= {x['item_id'] for x in json.loads(j)}
rows = c.execute('select n.speech_key, s.path from narration n left join speech_file s on s.key = n.speech_key where n.item_id in (%s)' % ','.join('?' * len(items)), list(items)).fetchall()
assert rows, 'no narration in the sessions'
assert all(p is not None for _, p in rows), rows
print('ok', len(rows))
PY"
```

Pass condition: each command exits 0 and the last line of `VAL_DEV_S08B_3.3/out.txt` starts with `ok`. The prebuild in command 2 does not call `_test/run_jobs`; the speech exists because the prebuild waits for it.

```gherkin
Scenario: VAL_DEV_S08B_4 The unit and integration tests pass
  # covers: SYS_STUDY_LocalSpeech, SYS_STUDY_SpeechAhead
  Given the clean clone
  When the verifier runs pytest
  Then no test fails
```

```bash
run_val.sh VAL_DEV_S08B_4 -- "ORGANON_SPEECH_ENGINE=fake python -m pytest -q tests testes"
```

Pass condition: exit 0.

After the last VAL: `serve.sh stop`.

## 8. Out of scope

- The Listen section (S08C).
- A second speech engine for languages outside the Kokoro list (a later decision).
- Narration of whole units written by the platform; the agent writes each narration text.
