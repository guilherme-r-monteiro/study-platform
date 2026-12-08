# S04A: Media ingestor: transcription, chapters, topic cuts, media download

Wave 5. Model class: low-budget implementer (reuse of `pscpp/audio.py`, `pscpp/transcritor.py` and `pscpp/trechos.py`). Size: M. Slice: 4.

## 1. Goal

Add the built-in `media` ingestor plugin. It transcribes an audio file, or the audio track of a video file, on the computer of the learner with faster-whisper, and gives timed passages and leaf units.
Units come from the chapters of the file when it has them, else from topic cuts, else from fixed time ranges.
Add the download of audio and video from media pages through `yt-dlp`, and the model download in `organon setup`.

- System requirements delivered: `SYS_STUDY_TextExtraction` (a transcript with time stamps for audio and video), `SYS_STUDY_SourceDownload` (audio, video and media pages).
- Acceptance scenarios moved forward: `VAL_STUDY_SetUpPathWithAgent` (an audiobook and a video), `VAL_STUDY_PhoneSession` (media units for the Watch section of S04B).

## 2. Depends on

| Step | What it gives |
|---|---|
| S03B | The ingest pipeline, `update_corpus_params` (with `leaf_min_seconds`, `leaf_max_seconds`), fixed time ranges, the outline (`seconds`, `minutes`), the report (`leaf_seconds`), the media locator `{"start_s", "end_s"}` |
| S03A | `add_source` with `url` (HTTP and HTTPS direct download into the raw corpus) and with `file_path` |
| S02D | Built-in plugin registration (state `confirmed`) and the worker protocol, with a request time limit per method |

## 3. Architecture slice

Components: `CMP_BuiltinIngestors`, `CMP_Transcriber`, `CMP_SourceIntake` (the media page path).
Read first: [speech-and-audio.md §2 and §3](../../architecture/speech-and-audio.md), [corpus-pipeline.md §2, §3, §4](../../architecture/corpus-pipeline.md), `pscpp/audio.py`, `pscpp/transcritor.py`, `pscpp/trechos.py` (windows and topic cuts).

### 3.1 Modules and the plugin

| Module | Public interface |
|---|---|
| `organon/speech/transcriber.py` | `transcribe(path: Path, language: str, model_dir: Path, threads: int) -> list[Segment]`; `Segment(start_s: float, end_s: float, text: str)`. faster-whisper `WhisperModel("small", device="cpu", compute_type="int8")` loaded from `model_dir`, `vad_filter=True`. S09B reuses it for spoken recalls |
| `organon/setup_models.py` | `MODELS: list[ModelSpec]` (name, Hugging Face repository, revision, files with SHA-256); `download_all(home) -> list[str]`; `verify_all(home) -> list[str]`. This step adds `faster-whisper-small` from `Systran/faster-whisper-small` at a pinned revision, with the SHA-256 of each file written in the code |
| `organon/cli.py` | `organon setup` calls `download_all`, then `verify_all`, and prints one line per model: `<name> ok` |
| `organon/corpus/media_download.py` | `fetch_media_page(url, dest_dir) -> Path`: `yt_dlp.YoutubeDL({"format": "bestaudio[ext=m4a]/bestaudio/best", "outtmpl": ..., "noplaylist": True, "quiet": True})`; no conversion, so no ffmpeg. Raises `Invalid(code="media_download_failed")` with the message of yt-dlp |
| `organon/corpus/intake.py` (S03A) | One change in `add_source_job`: when `type` is `audio` or `video` and the response of the URL has a `text/html` content type, call `fetch_media_page` and keep its file as the raw file instead of the HTML |

```text
plugins/builtin/media/
  plugin.json       id "media", version "1.0.0", kind "ingestor", contract "ingestor@1", license "Apache-2.0",
                    worker "worker/ingest.py",
                    kind_fields.file_types [".mp3", ".m4a", ".aac", ".wav", ".ogg", ".opus", ".flac", ".mp4", ".mkv", ".webm", ".mov", "audio/*", "video/*"],
                    needs.services ["whisper-model"]
  worker/ingest.py    method "ingest": params {raw_path, source, params, out_path, model_dir, threads}
  worker/chapters.py  chapters of MP4 and M4A files with mutagen (`MP4(path).chapters`); none for other formats
  worker/passages.py  segments to passages of 30 to 60 s, cut at segment ends
  worker/topics.py    topic cuts (pure, with an embed function as a parameter)
  fixtures/           a 10 s WAV and its expected JSON lines (with a stub transcriber)
  README.md
```

| Rule | Detail |
|---|---|
| Audio of a video | PyAV decodes the first audio stream; faster-whisper reads the file directly |
| Language | The language of the source (`source.language`) |
| Passages | Consecutive segments joined until the passage has at least 30 s; a passage ends at the first segment end at or after 30 s and never after 60 s unless one segment is longer. Locator `{"start_s", "end_s"}` rounded to 0.01 s |
| Chapters | When the file has chapters, each chapter is a unit with `structure_origin` = `media_chapter` and its start and end times |
| Topic cuts | Without chapters, when the duration is at least 2 × `leaf_min_seconds`: windows of 45 s with a step of 30 s; a cut where the cosine of neighbor windows is below the mean minus 0.5 standard deviations (the method of `pscpp/trechos.py`); `structure_origin` = `topic_cut`. Embeddings: fastembed `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` (the model of the existing installation), loaded from `model_dir` |
| Short media | Without chapters and shorter than 2 × `leaf_min_seconds`: no unit lines; the pipeline makes fixed time ranges with the warning `structure_fallback_range` |
| Size | `seconds` of each unit = end minus start; `words` = the word count of its passages |
| CPU | `threads` = `ORGANON_JOB_THREADS`; the job runs at low priority (`os.nice(10)` where the system has it) |

The worker needs the model files; the plugin declares the service `whisper-model`, and the host reports it as available when `verify_all` passes for that model.

### 3.2 Must not change

`pscpp/audio.py`, `pscpp/transcritor.py`, `pscpp/trechos.py`, `requirements.txt` (the existing installation keeps its pins), the pipeline modules of S03B, `tools/verify/`, `tests/fixtures/corpus/`.

## 4. Frameworks and libraries

faster-whisper 1.2.1, av 16.0.1 (the pin protects faster-whisper), yt-dlp 2026.12.6, fastembed 0.9.1, mutagen 1.48.1 (already pinned in `requirements.txt`; add the same pin to `pyproject.toml`).

## 5. Files to create or change

```text
plugins/builtin/media/...                   as §3.1
organon/speech/__init__.py  organon/speech/transcriber.py
organon/setup_models.py  organon/cli.py (setup)
organon/corpus/media_download.py  organon/corpus/intake.py (one branch)
pyproject.toml
tests/unit/plugins/media/test_passages.py  test_topics.py  test_chapters.py
tests/unit/corpus/test_media_download.py
tests/unit/test_setup_models.py
tests/integration/test_media_ingest.py      marked "model": skipped when the model is not downloaded
```

## 6. Tests to write first

| Test | Proves |
|---|---|
| `test_passages.py::test_passages_are_30_to_60_seconds_at_segment_ends` | Segments of 7 s give passages that end at segment ends, each 30 to 60 s, the last one shorter |
| `test_passages.py::test_long_segment_stays_whole` | A 75 s segment is one passage |
| `test_topics.py::test_cut_at_similarity_drop` | A fake embedding with two topics gives one cut at the change |
| `test_topics.py::test_short_media_gives_no_units` | 90 s with `leaf_min_seconds` 300 gives no unit lines |
| `test_chapters.py::test_chapters_become_units` | A stubbed chapter list of three chapters gives three `media_chapter` units with their times |
| `test_media_download.py::test_html_page_goes_to_yt_dlp` | With a stub `YoutubeDL` and a stub HTTP response of `text/html`, `fetch_media_page` is called with the page URL, and the raw file is the downloaded file |
| `test_media_download.py::test_direct_audio_url_does_not_call_yt_dlp` | A response of `audio/mp4` is kept as the raw file; the stub is not called |
| `test_setup_models.py::test_hash_mismatch_fails` | A changed model file makes `verify_all` fail with the file name |
| `test_media_ingest.py::test_fixture_audio_gives_timed_passages` | With the real model: the 90 s fixture gives passages from 0 s to about 90 s |

## 7. VALs

Setup: [protocol §3](../verification-protocol.md#3-setup-from-a-clean-clone) with `STEP=S04A`, then:

```bash
run_val.sh VAL_DEV_S04A_0.1 -- "organon setup | tee $EVIDENCE/setup.txt | grep -q 'faster-whisper-small ok'"
run_val.sh VAL_DEV_S04A_0.2 -- "serve.sh stop; serve.sh start"
api() { curl -sf -X POST -H 'content-type: application/json' -d "$2" "http://127.0.0.1:$ORGANON_PORT/api/v1/$1"; }
export -f api
python -m http.server 8797 --bind 127.0.0.1 --directory tests/fixtures/corpus > "$EVIDENCE/http.log" 2>&1 & echo $! > "$WORK/http.pid"
plan() {
cat > "$WORK/$1.json" <<JSON
{"steps": [
  {"op": "create_subject", "body": {"title": "Spanish $1", "language": "es"}, "save": {"subject": ".subject_id"}},
  {"op": "add_source", "body": {"subject_id": "\${subject}", $2, "type": "$3", "language": "es", "title": "$1"}, "save": {"source": ".source_id", "job": ".job_id"}},
  {"op": "get_job", "body": {"job_id": "\${job}"}, "until": ".state == \"done\"", "timeout_s": 900}
]}
JSON
}
plan audio "\"url\": \"http://127.0.0.1:8797/es-quijote-90s.m4a\"" audio
plan video "\"file_path\": \"$PWD/tests/fixtures/corpus/es-quijote-20s.mp4\"" video
for k in audio video; do
  run_val.sh VAL_DEV_S04A_0.$k -- "apiseq.py $WORK/$k.json --vars $EVIDENCE/$k.json"
  S=$(jq -r .subject $EVIDENCE/$k.json); R=$(jq -r .source $EVIDENCE/$k.json)
  api get_outline "{\"subject_id\": \"$S\", \"source_id\": \"$R\"}" > "$EVIDENCE/outline_$k.json"
  api get_ingest_report "{\"subject_id\": \"$S\", \"source_id\": \"$R\"}" > "$EVIDENCE/report_$k.json"
  for U in $(jq -r '.. | objects | select(.is_leaf == true) | .unit_id' "$EVIDENCE/outline_$k.json"); do
    api get_unit "{\"subject_id\": \"$S\", \"unit_id\": \"$U\", \"format\": \"passages\"}"
  done | jq -s '[.[].passages[]]' > "$EVIDENCE/passages_$k.json"
done
```

`VAL_DEV_S04A_0` is the setup. When it fails, every VAL of the step fails. The audio comes through the HTTP download path from a local server, so no VAL needs the internet after `organon setup`.

```gherkin
Scenario: VAL_DEV_S04A_1 An audio file gives timed passages and a leaf unit
  # covers: SYS_STUDY_TextExtraction
  Given the 90 s fixture recording is ingested with the media ingestor
  When the verifier reads the report, the outline and the passages
  Then the passages start at 0 s, are in time order without a gap of more than 2 s, end between 85 s and 90.5 s, and each is at most 60 s long except a single long segment
  And the transcript has the word LibriVox
  And the leaf unit has its start and end time and its seconds
```

```bash
run_val.sh VAL_DEV_S04A_1.1 -- "jq -e '.ingestor == \"media\" and .state == \"done\" and (.leaf_seconds != null)' $EVIDENCE/report_audio.json"
run_val.sh VAL_DEV_S04A_1.2 -- "jq -e 'length > 0 and .[0].locator.start_s <= 2 and (.[-1].locator.end_s >= 85 and .[-1].locator.end_s <= 90.5) and ([range(1; length) as \$i | .[\$i].locator.start_s - .[\$i - 1].locator.end_s] | all(. <= 2 and . >= -0.01)) and ([.[] | .locator.end_s - .locator.start_s] | map(select(. > 60.5)) | length) <= 1' $EVIDENCE/passages_audio.json"
run_val.sh VAL_DEV_S04A_1.3 -- "jq -e '[.[].text] | join(\" \") | test(\"libri ?[bv]ox\"; \"i\")' $EVIDENCE/passages_audio.json"
run_val.sh VAL_DEV_S04A_1.4 -- "jq -e '[.. | objects | select(.is_leaf == true)] | (length >= 1) and all(.seconds > 0 and .locator_start.start_s >= 0 and .locator_end.end_s > .locator_start.start_s and .minutes > 0)' $EVIDENCE/outline_audio.json"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S04A_2 A short recording without chapters gets a fixed time range with a warning
  # covers: SYS_STUDY_TextExtraction
  Given the 90 s fixture has no chapters and is shorter than 2 × leaf_min_seconds
  When the verifier reads the report
  Then the structure origin is page_range and the warnings have structure_fallback_range
```

```bash
run_val.sh VAL_DEV_S04A_2 -- "jq -e '.structure_origin == \"page_range\" and (.warnings | any(.code == \"structure_fallback_range\"))' $EVIDENCE/report_audio.json"
```

Pass condition: exit 0.

```gherkin
Scenario: VAL_DEV_S04A_3 A video gives timed passages from its audio track
  # covers: SYS_STUDY_TextExtraction
  Given the 20 s fixture video is ingested from a local file
  When the verifier reads the passages
  Then there is at least one passage, the last one ends between 15 s and 20.5 s, and the source type is video
```

```bash
run_val.sh VAL_DEV_S04A_3.1 -- "jq -e 'length >= 1 and .[-1].locator.end_s >= 15 and .[-1].locator.end_s <= 20.5' $EVIDENCE/passages_video.json"
run_val.sh VAL_DEV_S04A_3.2 -- "S=\$(jq -r .subject $EVIDENCE/video.json); api list_sources \"{\\\"subject_id\\\": \\\"\$S\\\"}\" | jq -e '.sources[0].type == \"video\" and .sources[0].ingest_state == \"done\"'"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S04A_4 An audio source downloaded by URL keeps its origin and its unchanged file
  # covers: SYS_STUDY_SourceDownload
  Given the fixture recording is served on 127.0.0.1:8797
  When the agent adds it by its URL
  Then the source has the URL as its origin and the SHA-256 of the fixture file
  And the raw file in the subject folder has the same SHA-256
```

```bash
H=$(grep ' es-quijote-90s.m4a$' tests/fixtures/corpus/MANIFEST.sha256 | cut -d' ' -f1)
run_val.sh VAL_DEV_S04A_4.1 -- "S=\$(jq -r .subject $EVIDENCE/audio.json); api list_sources \"{\\\"subject_id\\\": \\\"\$S\\\"}\" | jq -e --arg h $H '.sources[0].origin_url == \"http://127.0.0.1:8797/es-quijote-90s.m4a\" and .sources[0].sha256 == \$h and .sources[0].type == \"audio\"'"
run_val.sh VAL_DEV_S04A_4.2 -- "S=\$(jq -r .subject $EVIDENCE/audio.json); ls $ORGANON_HOME/subjects/\$S/files/raw/ | grep -q \"^$H\\.\" && test \$(sha256sum $ORGANON_HOME/subjects/\$S/files/raw/$H.* | cut -d' ' -f1) = $H"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S04A_5 The media plugin passes the kit checks and the tests pass
  # covers: SYS_STUDY_TextExtraction, SYS_STUDY_SourceDownload
  Given the clean clone with the model downloaded
  When the verifier runs the kit check and pytest
  Then no check and no test fails, and the media-page test with the stub of yt-dlp ran
```

```bash
run_val.sh VAL_DEV_S04A_5.1 -- "organon plugin check plugins/builtin/media > $EVIDENCE/media_check.json; jq -e '.checks | all(.status != \"failed\")' $EVIDENCE/media_check.json"
run_val.sh VAL_DEV_S04A_5.2 -- "python -m pytest -q tests testes -rA | tee $EVIDENCE/pytest.txt | tail -1 | grep -vq failed && grep -q 'PASSED.*test_html_page_goes_to_yt_dlp' $EVIDENCE/pytest.txt"
kill "$(cat "$WORK/http.pid")"
```

Pass condition: each command exits 0.

After the last VAL: `serve.sh stop`.

## 8. Out of scope

- The Watch section (S04B).
- Transcription of spoken recalls (S09B reuses `organon/speech/transcriber.py`).
- Downloads of media pages in a VAL: they need the internet and a third-party site, so a unit test with a stub covers them.
- The choice of the embedding model for search (S05A); topic cuts keep the model of the existing installation inside the plugin.
