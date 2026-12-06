# S03A: Source intake: download, import, raw corpus, origin

Wave 2. Model class: low-budget implementer (file copy, hash and HTTP download). Size: M. Slice: 3.

## 1. Goal

Let the agent add a source to a subject from a URL or a local file. Organon keeps the file unchanged in the raw corpus, records its origin and its hash, and starts the job that later steps use to ingest it.
After this step `add_source` and `list_sources` work, the same file twice gives one source, and subject files are served at `/media/`.

- System requirements delivered: `SYS_STUDY_SourceDownload` (direct files and local files; media pages through `yt-dlp` come in S04A), `SYS_STUDY_RawCorpus`, `SYS_STUDY_OriginRecord`.
- Acceptance scenarios moved forward: `VAL_STUDY_SetUpPathWithAgent`.

## 2. Depends on

| Step | What it gives |
|---|---|
| S01A | Store and migrations, operation registry, job runner, clock, the subject folders |

## 3. Architecture slice

Component: `CMP_SourceIntake` (with `CMP_Store`). Read first: [corpus-pipeline.md §1 and §2](../../architecture/corpus-pipeline.md), [data-model.md §2.1](../../architecture/data-model.md), [agent-api.md §2.2](../../architecture/agent-api.md), the [README §8.1](../README.md#81-interface-ledger) rows `add_source` and `list_sources`.

### 3.1 Operations

| Operation | Who | Writes | Input | Output |
|---|---|---|---|---|
| `add_source` | A | yes | As the ledger: `{"subject_id", "url"?, "file_path"?, "type", "language", "title", "ingestor"?, "parent_id"?, "license_note"?}` | `{"source_id", "job_id", "duplicate": bool}` |
| `list_sources` | A, W | no | `{"subject_id", "limit"?, "cursor"?}` | As the ledger |

Rules of `add_source`:

1. Exactly one of `url` and `file_path`, else 422 with `field` `url` and the code `one_of_url_or_file`. `type` is a `SourceType` (`StrEnum`): `book`, `pdf`, `web`, `audio`, `video`, `course`, `slides`, `text`.
2. `url` must be `https://`. When `ORGANON_TEST_MODE=1`, `http://127.0.0.1:<port>/` is also accepted, for the VALs. Another scheme gives 422 `unsupported_url`.
3. `file_path` must be an absolute path of a readable file, else 422 `file_not_found`. The file is copied, never moved or changed.
4. `type = course` takes a `url` and makes a parent record only: no download, no file, no job (`job_id` is null). Other sources name it in `parent_id`; an unknown `parent_id` gives 404 `unknown_source`.
5. For a local file, the hash is computed in the call. When a source of the subject has the same SHA-256, the call returns that `source_id`, `duplicate: true`, the `job_id` of its last intake job, and adds no row.
6. For a URL, when a source has the same `origin_url`, the call returns it with `duplicate: true`. Otherwise it adds the row with `sha256` null and submits the job; when the download ends and the hash equals an existing source, the job deletes the new row and its result is `{"source_id": <existing id>, "duplicate": true}`.
7. The job kind is `add_source`. Its handler `organon/corpus/intake.py::add_source_job` downloads (for a URL) with httpx 0.29.0 (follow redirects, timeout 60 s, maximum 2 GB, streamed to a temporary file in `files/raw/`), computes the SHA-256, moves the temporary file to `files/raw/<sha256>.<ext>`, sets the file read-only (mode 0444), fills `sha256`, `bytes` and `raw_path`, and then calls `organon/corpus/ingest_entry.py::ingest_source(conn, source_id, ingestor)`.
8. In this step `ingest_source` only returns `{"ingested": false, "reason": "no ingestor"}`. S03B replaces its body. The job result is `{"source_id", "duplicate": false, "ingest": <result of ingest_source>}`.
9. `<ext>` is the lowercase extension of the file name or of the URL path; else from the `Content-Type` (`application/pdf` → `pdf`, `audio/mpeg` → `mp3`, `audio/mp4` → `m4a`, `video/mp4` → `mp4`, `text/html` → `html`, `text/markdown` and `text/plain` → `md` and `txt`); else `bin`.
10. A failed download sets the job state `failed` with the code `download_failed` and the HTTP status in the message; the source row stays with `sha256` null so that the agent sees it.

`ingest_state` of `list_sources` is the state of the last job of the source; `done` for a `course` record.

### 3.2 Media route

`GET /media/<subject_id>/<relative path>` serves a file under `subjects/<subject_id>/files/` with `Content-Type` from the extension, `Accept-Ranges: bytes`, and status 206 for a `Range` request.
A path that leaves `files/` after normalization, or an unknown subject, gives 404. The route is in `organon/api/media.py`, registered in `create_app`.

### 3.3 Table (migration `0300_source.sql`)

| Table | Columns |
|---|---|
| `source` | `id TEXT PRIMARY KEY` (`src-` plus 10 hex), `title TEXT NOT NULL`, `type TEXT NOT NULL CHECK (type IN (...the 8 values))`, `language TEXT NOT NULL`, `origin_url TEXT`, `origin_path TEXT`, `entered_at TEXT NOT NULL`, `sha256 TEXT`, `bytes INTEGER`, `raw_path TEXT`, `parent_id TEXT REFERENCES source(id)`, `license_note TEXT`, `ingestor TEXT`, `intake_job_id TEXT`; unique index on `sha256` where it is not null |

`raw_path` is relative to the subject folder, for example `files/raw/<sha256>.md`. The database never holds the file content.

### 3.4 Must not change

`organon/api/registry.py`, `organon/store/migrations.py`, `organon/jobs/runner.py` (use them as they are), `pscpp/`, `scripts/`, `testes/`, `tools/verify/`, `tests/fixtures/corpus/`.

## 4. Frameworks and libraries

httpx 0.29.0 (installed by S01A), standard library `hashlib`, `shutil`, `mimetypes`. Tests use pytest 9.2.0.

## 5. Files to create or change

```text
organon/corpus/__init__.py
organon/corpus/intake.py             add_source operation logic and add_source_job
organon/corpus/ingest_entry.py       ingest_source placeholder
organon/corpus/models.py             SourceType, AddSourceIn, AddSourceOut, SourceOut, ListSourcesIn, ListSourcesOut
organon/ops/sources.py               registers add_source and list_sources
organon/api/media.py                 GET /media/... with ranges
organon/api/app.py                   mounts the media route
organon/store/migrations/0300_source.sql
tests/unit/corpus/test_intake_rules.py
tests/integration/test_add_source.py
tests/integration/test_media_route.py
```

## 6. Tests to write first

| Test | Proves |
|---|---|
| `test_intake_rules.py::test_exactly_one_of_url_and_file` | Both or neither give 422 `one_of_url_or_file` |
| `test_intake_rules.py::test_extension_choice` | File name, URL path and `Content-Type` give the extensions of rule 9 |
| `test_add_source.py::test_local_file_is_copied_unchanged` | The raw file has the same SHA-256 as the original, is read-only, and the original still exists |
| `test_add_source.py::test_origin_record_fields` | Title, type, path, `entered_at` (from the clock), SHA-256, language and license note are stored |
| `test_add_source.py::test_same_file_twice_gives_one_source` | The second call returns the first `source_id`, `duplicate: true`, and the table has one row |
| `test_add_source.py::test_url_download_with_stub_server` | A local `http.server` in test mode serves a fixture file; the job ends `done` and the raw file hash equals the fixture hash |
| `test_add_source.py::test_url_duplicate_by_hash_after_download` | Two URLs that serve the same bytes give one source; the second job result has `duplicate: true` |
| `test_add_source.py::test_failed_download_is_typed` | A 404 URL gives a failed job with `download_failed` |
| `test_add_source.py::test_course_parent_record` | A `course` with a URL has no job; a child with `parent_id` lists under it |
| `test_media_route.py::test_range_request_gives_206` | `Range: bytes=0-99` gives 206 and 100 bytes |
| `test_media_route.py::test_path_outside_files_is_404` | `../subject.sqlite` gives 404 |

## 7. VALs

Setup: [protocol §3](../verification-protocol.md#3-setup-from-a-clean-clone) with `STEP=S03A`, then `serve.sh start`, SEED_SUBJECT of [protocol §7.3](../verification-protocol.md#73-seeds) saved as `$WORK/seed_subject.json`, and a local file server for the download VALs:

```bash
apiseq.py $WORK/seed_subject.json --vars $EVIDENCE/vars.json
python -m http.server 8797 --bind 127.0.0.1 --directory tests/fixtures/corpus > "$EVIDENCE/files.log" 2>&1 & echo $! > "$WORK/files.pid"
S=$(jq -r .subject $EVIDENCE/vars.json)
```

```gherkin
Scenario: VAL_DEV_S03A_1 A local file enters the raw corpus unchanged with its origin
  # covers: SYS_STUDY_SourceDownload, SYS_STUDY_RawCorpus, SYS_STUDY_OriginRecord
  Given a subject
  When the agent adds the fixture PDF from its local path
  Then the raw file has the hash of the fixture, cannot be written, and list_sources shows the origin
```

```bash
cat > $WORK/add_local.json <<EOF
{"steps": [
  {"op": "add_source", "body": {"subject_id": "$S", "file_path": "$PWD/tests/fixtures/corpus/es-quijote-toc.pdf", "type": "pdf", "language": "es", "title": "Quijote PDF", "license_note": "public domain"}, "save": {"src_pdf": ".source_id", "job_pdf": ".job_id"}, "expect": ".duplicate == false"},
  {"op": "get_job", "body": {"job_id": "\${job_pdf}"}, "until": ".state == \"done\""},
  {"op": "list_sources", "body": {"subject_id": "$S"}, "expect": ".sources[0] | .title == \"Quijote PDF\" and .type == \"pdf\" and .language == \"es\" and (.origin_path | endswith(\"es-quijote-toc.pdf\")) and (.sha256 | length == 64) and .entered_at != null and .license_note == \"public domain\""}
]}
EOF
run_val.sh VAL_DEV_S03A_1.1 -- "apiseq.py $WORK/add_local.json --vars $EVIDENCE/vars.json"
run_val.sh VAL_DEV_S03A_1.2 -- "H=\$(sha256sum tests/fixtures/corpus/es-quijote-toc.pdf | cut -d' ' -f1); F=$ORGANON_HOME/subjects/$S/files/raw/\$H.pdf; test -f \$F && test \"\$(sha256sum \$F | cut -d' ' -f1)\" = \$H && test ! -w \$F && test -f tests/fixtures/corpus/es-quijote-toc.pdf"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S03A_2 The same file twice gives one source
  # covers: SYS_STUDY_OriginRecord, SYS_STUDY_RawCorpus
  Given the PDF is in the corpus
  When the agent adds it again
  Then the answer names the same source with duplicate true and the subject has one source with that hash
```

```bash
cat > $WORK/add_again.json <<EOF
{"steps": [
  {"op": "add_source", "body": {"subject_id": "$S", "file_path": "$PWD/tests/fixtures/corpus/es-quijote-toc.pdf", "type": "pdf", "language": "es", "title": "Again"}, "expect": ".duplicate == true and .source_id == \"\${src_pdf}\""},
  {"op": "list_sources", "body": {"subject_id": "$S"}, "expect": "[.sources[] | select(.sha256 != null)] | group_by(.sha256) | all(length == 1)"}
]}
EOF
run_val.sh VAL_DEV_S03A_2 -- "apiseq.py $WORK/add_again.json --vars $EVIDENCE/vars.json"
```

Pass condition: exit 0.

```gherkin
Scenario: VAL_DEV_S03A_3 A source downloads from a URL
  # covers: SYS_STUDY_SourceDownload, SYS_STUDY_OriginRecord
  Given a local file server in test mode
  When the agent adds the audio fixture by URL
  Then the job ends done, the origin URL is stored and the raw file has the hash of the fixture
```

```bash
cat > $WORK/add_url.json <<EOF
{"steps": [
  {"op": "add_source", "body": {"subject_id": "$S", "url": "http://127.0.0.1:8797/es-quijote-90s.m4a", "type": "audio", "language": "es", "title": "Quijote audio"}, "save": {"src_audio": ".source_id", "job_audio": ".job_id"}},
  {"op": "get_job", "body": {"job_id": "\${job_audio}"}, "until": ".state == \"done\"", "timeout_s": 120},
  {"op": "list_sources", "body": {"subject_id": "$S"}, "expect": "[.sources[] | select(.source_id == \"\${src_audio}\")][0] | .origin_url == \"http://127.0.0.1:8797/es-quijote-90s.m4a\" and .sha256 != null"}
]}
EOF
run_val.sh VAL_DEV_S03A_3.1 -- "apiseq.py $WORK/add_url.json --vars $EVIDENCE/vars.json"
run_val.sh VAL_DEV_S03A_3.2 -- "H=\$(sha256sum tests/fixtures/corpus/es-quijote-90s.m4a | cut -d' ' -f1); test -f $ORGANON_HOME/subjects/$S/files/raw/\$H.m4a"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S03A_4 Bad inputs get typed errors
  # covers: SYS_STUDY_SourceDownload
  Given the server runs
  When the agent sends both a URL and a file, a missing file, and an ftp URL
  Then each answer is 422 with the code of the rule
```

```bash
run_val.sh VAL_DEV_S03A_4.1 -- "test \$(curl -s -o $EVIDENCE/e1.json -w '%{http_code}' -X POST -H 'content-type: application/json' -d '{\"subject_id\": \"$S\", \"url\": \"https://example.org/a.pdf\", \"file_path\": \"/tmp/a.pdf\", \"type\": \"pdf\", \"language\": \"es\", \"title\": \"x\"}' http://127.0.0.1:$ORGANON_PORT/api/v1/add_source) = 422 && jq -e '.errors[0].code == \"one_of_url_or_file\"' $EVIDENCE/e1.json"
run_val.sh VAL_DEV_S03A_4.2 -- "test \$(curl -s -o $EVIDENCE/e2.json -w '%{http_code}' -X POST -H 'content-type: application/json' -d '{\"subject_id\": \"$S\", \"file_path\": \"/nonexistent/a.pdf\", \"type\": \"pdf\", \"language\": \"es\", \"title\": \"x\"}' http://127.0.0.1:$ORGANON_PORT/api/v1/add_source) = 422 && jq -e '.errors[0].code == \"file_not_found\"' $EVIDENCE/e2.json"
run_val.sh VAL_DEV_S03A_4.3 -- "test \$(curl -s -o $EVIDENCE/e3.json -w '%{http_code}' -X POST -H 'content-type: application/json' -d '{\"subject_id\": \"$S\", \"url\": \"ftp://example.org/a.pdf\", \"type\": \"pdf\", \"language\": \"es\", \"title\": \"x\"}' http://127.0.0.1:$ORGANON_PORT/api/v1/add_source) = 422 && jq -e '.errors[0].code == \"unsupported_url\"' $EVIDENCE/e3.json"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S03A_5 Subject files are served with ranges and nothing outside them
  # covers: SYS_STUDY_RawCorpus
  Given the audio source is in the raw corpus
  When the verifier asks for a byte range of it and for a path outside the files folder
  Then the range gives 206 with 100 bytes and the other path gives 404
```

```bash
run_val.sh VAL_DEV_S03A_5.1 -- "H=\$(sha256sum tests/fixtures/corpus/es-quijote-90s.m4a | cut -d' ' -f1); test \$(curl -s -o $EVIDENCE/range.bin -w '%{http_code}' -H 'Range: bytes=0-99' http://127.0.0.1:$ORGANON_PORT/media/$S/raw/\$H.m4a) = 206 && test \$(stat -c %s $EVIDENCE/range.bin) = 100"
run_val.sh VAL_DEV_S03A_5.2 -- "test \$(curl -s --path-as-is -o /dev/null -w '%{http_code}' http://127.0.0.1:$ORGANON_PORT/media/$S/../subject.sqlite) = 404"
```

Pass condition: each command exits 0.

```gherkin
Scenario: VAL_DEV_S03A_6 The tests of the step pass
  # covers: SYS_STUDY_SourceDownload, SYS_STUDY_RawCorpus, SYS_STUDY_OriginRecord
  Given the clean clone
  When the verifier runs pytest
  Then no test fails
```

```bash
run_val.sh VAL_DEV_S03A_6 -- "python -m pytest -q tests testes"
```

Pass condition: exit 0.

After the last VAL: `kill "$(cat "$WORK/files.pid")"; serve.sh stop`.

## 8. Out of scope

- Ingest, structure and passages (S03B), the ingestors (S03C, S03D, S04A).
- Audio and video pages through `yt-dlp` (S04A adds them to `add_source_job`).
- The Corpus section (S03E).
