# Contract: audio grader, version 1 (`audio-grader@1`)

## Purpose

An audio grader scores a recording of the learner against a reference, for example the pronunciation of a text.
The grade service calls it in a worker process. The web interface shows each error at its time on the recording.

## Manifest fields of the kind (`kind_fields`)

| Field | Content | Rule |
|---|---|---|
| `reference_kinds` | Any of `text`, `audio`, `midi`, `score` | At least one |

The manifest also needs `worker`. `schemas` is `{}`.

## Schemas

The params and the result of `audio_grade` are `$defs/audio_grade_params` and `$defs/audio_grade_result` of [worker-messages.schema.json](worker-messages.schema.json).

## Messages

| Message | Content |
|---|---|
| `health` | Params `{}`; result `{"status": "ok"}`. The library answers it |
| `audio_grade` | Params `{"recording_path", "reference"}`; result `{"score": 0..1, "errors": [{"start_s", "end_s", "label", "message"}], "segments"?: [{"start_s", "end_s", "score"}]}` |

## Rules

1. The worker file calls `register('audio_grade', fn)` from `organon_worker`.
2. Error times are in seconds from the start of the recording.
3. The recording is read only. The worker gets a clean environment and the plugin folder as its working folder.

## Fixtures

`fixtures/recordings/<name>.wav` and `fixtures/recordings/<name>.json`, with `{"reference", "expected_score", "tolerance", "expected_errors": [{"start_s", "end_s", "label"}]}`.
The check accepts a score within `tolerance`, and each error start and end within 0.2 s.

## Checks

`package.manifest_valid`, `package.contract_supported`, `package.files_exist`, `package.license_spdx`, `audio.fixtures_match`, `worker.health`.

## Versions

A breaking change of this contract makes a new major version. The platform supports the current and the previous major version.
A plugin of a new major version can ship a `migrate` function from the previous major body to the new body. The agent runs it through the API.

## Example

The template `templates/audio-grader` gives score 1.0 to a recording from 0.5 s to 30 s long. Else it gives 0.0 and one error over the full recording.

`plugin.json`:

```json
{
  "id": "template-audio-grader",
  "version": "1.0.0",
  "kind": "audio-grader",
  "contract": "audio-grader@1",
  "title": "Template length grader",
  "description": "Gives full score to a recording from 0.5 s to 30 s long, and zero with one error over the recording when it is not.",
  "license": "Apache-2.0",
  "worker": "worker/main.py",
  "schemas": {},
  "needs": {
    "devices": [],
    "services": []
  },
  "fixtures": "fixtures",
  "kind_fields": {
    "reference_kinds": [
      "text"
    ]
  }
}
```

`fixtures/recordings/silence-1s.json`:

```json
{
  "reference": {
    "kind": "text",
    "text": "Good morning"
  },
  "expected_score": 1.0,
  "tolerance": 0.001,
  "expected_errors": []
}
```
